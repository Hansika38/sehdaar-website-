import os
import random
import secrets
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from dotenv import load_dotenv

from db import execute_query, test_connection
from security import (
    hash_password, verify_password, hash_otp,
    generate_jwt, decode_jwt, token_required
)

# Import Blueprints
from blueprints.dashboard import dashboard_bp
from blueprints.farms import farms_bp
from blueprints.fish import fish_bp
from blueprints.medical import medical_bp
from blueprints.sensors import sensors_bp
from blueprints.settings import settings_bp
from blueprints.staff import staff_bp
from blueprints.visitors import visitors_bp
from blueprints.accounting import accounting_bp
from blueprints.reports import reports_bp
from archive_worker import start_archiver_background_thread, run_telemetry_archiving
from mailer import send_otp_email, send_password_reset_email

load_dotenv(override=True)

FLASK_ENV = os.getenv('FLASK_ENV', 'production')


def run_db_migrations():
    """
    Safe, idempotent schema migrations that run automatically at every server
    startup. Each ALTER TABLE is guarded by an information_schema check so it
    never fails if the column already exists.
    """
    migrations = [
        # BATCH_T — add AVERAGE_WEIGHT_GRAMS if missing (needed for fish growth
        # chart and for the avg weight column on the fish inventory page)
        """
        ALTER TABLE BATCH_T
            ADD COLUMN IF NOT EXISTS
                AVERAGE_WEIGHT_GRAMS DECIMAL(8,2) DEFAULT NULL
                COMMENT 'Average fish weight in grams at last measurement'
        """,
    ]
    for sql in migrations:
        try:
            execute_query(sql.strip())
        except Exception as e:
            # MySQL 5.x doesn't support IF NOT EXISTS on ALTER TABLE — use the
            # slower information_schema fallback so the server still boots.
            col_name = None
            if 'AVERAGE_WEIGHT_GRAMS' in sql:
                col_name = 'AVERAGE_WEIGHT_GRAMS'
            if col_name and '1060' in str(e):   # 1060 = Duplicate column name
                print(f"[Migration] Column {col_name} already exists — skipping.")
            elif col_name:
                # Final fallback: check existence then alter
                try:
                    exists = execute_query("""
                        SELECT COUNT(*) AS cnt
                        FROM information_schema.COLUMNS
                        WHERE TABLE_SCHEMA = DATABASE()
                          AND TABLE_NAME  = 'BATCH_T'
                          AND COLUMN_NAME = %s
                    """, (col_name,), fetchone=True)
                    if not (exists and int(exists.get('cnt', 0)) > 0):
                        execute_query(f"""
                            ALTER TABLE BATCH_T
                                ADD COLUMN {col_name} DECIMAL(8,2) DEFAULT NULL
                        """)
                        print(f"[Migration] Added column BATCH_T.{col_name}")
                    else:
                        print(f"[Migration] Column BATCH_T.{col_name} already present.")
                except Exception as ie:
                    print(f"[Migration] Fallback migration error for {col_name}: {ie}")
            else:
                print(f"[Migration] Warning: {e}")


frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Website Frontend'))
app = Flask(__name__, static_folder=frontend_dir, static_url_path='')

@app.route('/')
def serve_index():
    return app.send_static_file('index.html')

@app.route('/<path:path>')
def serve_static_files(path):
    if not path.startswith('api/') and os.path.exists(os.path.join(frontend_dir, path)):
        return app.send_static_file(path)
    return jsonify({'error': 'Not found'}), 404

# SECURITY FIX: CORS allow-list
_allowed_origins = [o.strip() for o in os.getenv('ALLOWED_ORIGINS', '').split(',') if o.strip()]
if not _allowed_origins or FLASK_ENV == 'development':
    _allowed_origins = '*'
CORS(app, resources={r"/api/*": {"origins": _allowed_origins}})

# SECURITY FIX (the "1000 OTPs" problem): there was no rate limiting
# anywhere in this codebase before (flask-limiter wasn't even installed).
# This adds a sane global default plus tighter limits on the auth endpoints
# that are cheapest to abuse (OTP spam, login brute-forcing, password
# reset spam) — see the @limiter.limit(...) lines below on each route.
# In-memory storage is fine for a single server process; if you ever run
# multiple worker processes/machines, point storage_uri at Redis instead,
# otherwise each process enforces its own separate counter.
limiter = Limiter(app=app, key_func=get_remote_address, default_limits=["300 per hour"])

# Register Blueprints
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(farms_bp, url_prefix='/api/farms')
app.register_blueprint(fish_bp, url_prefix='/api/fish')
app.register_blueprint(medical_bp, url_prefix='/api/medical')
app.register_blueprint(sensors_bp, url_prefix='/api/sensors')
app.register_blueprint(settings_bp, url_prefix='/api/settings')
app.register_blueprint(staff_bp, url_prefix='/api/staff')
app.register_blueprint(visitors_bp, url_prefix='/api/visitors')
app.register_blueprint(accounting_bp, url_prefix='/api/accounting')
app.register_blueprint(reports_bp, url_prefix='/api/reports')

# Start 4-Hour Background Archiving Worker Thread
try:
    start_archiver_background_thread()
except Exception as _e:
    print(f"Archiver thread init note: {_e}")

# Run idempotent schema migrations (add missing columns, etc.)
try:
    run_db_migrations()
except Exception as _me:
    print(f"[Migration] Startup migration note: {_me}")



_ACTION_MAP = {
    # SECURITY FIX: this used to insert into SECURITY_LOG_T, a table that
    # doesn't exist anywhere in the actual schema — every call silently
    # failed (caught by the bare except below), meaning there was NO audit
    # trail at all for logins/OTP/logout events, despite the code appearing
    # to log them everywhere. Now writes to the real LOGIN_LOG_T table,
    # mapped onto its actual ACTION enum ('LOGIN','LOGOUT','TIMEOUT',
    # 'OTP_SENT','OTP_VERIFIED','OTP_FAILED'). Event types with no direct
    # enum match are folded into the closest one, with detail preserved in NOTE.
    'USER_REGISTERED': 'LOGIN',
    'LOGIN_SUCCESS': 'LOGIN',
    'LOGIN_FAILED': 'LOGIN',
    'LOGOUT': 'LOGOUT',
    'OTP_SENT': 'OTP_SENT',
    'OTP_SUCCESS': 'OTP_VERIFIED',
    'OTP_FAILED': 'OTP_FAILED',
    'FORGOT_PASSWORD': 'LOGIN',
    'PASSWORD_RESET': 'LOGIN',
}


def log_security_event(event_type, details, login_id=None, ip_address=None):
    """Log authentication/security events into LOGIN_LOG_T (the real audit table)."""
    action = _ACTION_MAP.get(event_type, 'LOGIN')
    try:
        if not ip_address:
            ip_address = request.remote_addr
        execute_query("""
            INSERT INTO LOGIN_LOG_T (LOGIN_ID, REMOTE_ADDR, USER_AGENT, ACTION, NOTE, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (login_id, ip_address, (request.headers.get('User-Agent', '') or '')[:255], action, f"{event_type}: {details}"[:255]))
    except Exception as e:
        print(f" Failed to log security event: {e}")

@app.route('/', methods=['GET'])
def root_home():
    """Root endpoint welcoming visitors and providing API health status."""
    return jsonify({
        'success': True,
        'message': 'SEHDAAR LLP Aquaculture Backend API is Live!',
        'api_version': '1.0',
        'health_check': '/api/health',
        'timestamp': datetime.now().isoformat()
    }), 200

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint for Python backend and MySQL connection."""
    db_ok = test_connection()
    status = 'UP' if db_ok else 'DOWN'
    return jsonify({
        'status': status,
        'service': 'SEHDAAR LLP Python Backend API',
        'database': 'CONNECTED' if db_ok else 'DISCONNECTED',
        'timestamp': datetime.now().isoformat()
    }), (200 if db_ok else 500)

@app.route('/api/auth/health', methods=['GET'])
def auth_health_check():
    """Alias health check for Railway deployment healthcheck path."""
    return health_check()


@app.route('/api/auth/signup', methods=['POST'])
@limiter.limit("10 per hour")
def signup():
    """User registration endpoint."""
    data = request.get_json() or {}
    display_name = data.get('displayName', '').strip()
    legal_name = data.get('legalName', '').strip()
    email = data.get('email', '').strip().lower()
    entity_type = data.get('entityType', 'INDIVIDUAL').upper()
    mobile = data.get('mobile', '').strip()
    aadhaar_id = data.get('aadhaarId', '').strip()
    address = data.get('address', '').strip()
    password = data.get('password', '')
    confirm_password = data.get('confirmPassword', '')

    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and Password are required.'}), 400

    if password != confirm_password:
        return jsonify({'success': False, 'message': 'Passwords do not match.'}), 400

    existing_email = execute_query("SELECT LOGIN_ID FROM LOGIN_T WHERE LOWER(LOGIN_EMAIL) = %s", (email,), fetchone=True)
    if existing_email:
        return jsonify({'success': False, 'message': 'Account with this email already exists.'}), 409

    clean_mobile = ''.join(filter(str.isdigit, mobile))
    if clean_mobile and len(clean_mobile) != 10:
        return jsonify({'success': False, 'message': 'Invalid mobile number. Please enter a valid 10-digit mobile number (e.g., 9876543210).'}), 400

    if clean_mobile:
        existing_mobile = execute_query("SELECT USER_ID FROM USER_T WHERE MOBILE LIKE %s", (f"%{clean_mobile}%",), fetchone=True)
        if existing_mobile:
            return jsonify({'success': False, 'message': 'Account with this mobile number already exists.'}), 409

    try:
        hashed_pw, salt, iterations = hash_password(password)
        # SECURITY FIX: this was hardcoded to ROLE_ID = 1, which is SUPER_ADMIN
        # in LOGIN_ROLE_T's seed data — every single public signup was getting
        # full admin access to every farm's data. Public self-registration
        # should never be able to grant itself admin; changed to ROLE_ID = 2
        # (FARMER). Granting SUPER_ADMIN/SUPERVISOR/STAFF must go through the
        # authenticated /api/settings/admin/users/<id>/role endpoint instead.
        login_id = execute_query("""
            INSERT INTO LOGIN_T (LOGIN_EMAIL, LOGIN_PASSWORD, ROLE_ID, SALT, ITERATIONS, ENABLED, CREATED_ON)
            VALUES (%s, %s, 2, %s, %s, 1, NOW())
        """, (email, hashed_pw, salt, iterations))

        user_id = execute_query("""
            INSERT INTO USER_T (LOGIN_ID, DISPLAY_NAME, LEGAL_NAME, ENTITY_TYPE, MOBILE, AADHAAR_ID, ADDRESS, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """, (login_id, display_name or email.split('@')[0], legal_name, entity_type, mobile, aadhaar_id, address))

        log_security_event('USER_REGISTERED', f"New user registered: {email}", login_id=login_id)
        return jsonify({'success': True, 'message': 'Account registered successfully!', 'userId': user_id, 'loginId': login_id}), 201

    except Exception as e:
        print(f" Signup error: {e}")
        return jsonify({'success': False, 'message': f"Registration failed: {str(e)}"}), 500

@app.route('/api/auth/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    """Email & Password Login Endpoint."""
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not email or not password:
        return jsonify({'success': False, 'message': 'Please provide both email address and password.'}), 400

    try:
        user = execute_query("""
            SELECT 
                l.LOGIN_ID, 
                l.LOGIN_EMAIL, 
                l.LOGIN_PASSWORD, 
                l.SALT, 
                l.ITERATIONS, 
                l.ROLE_ID, 
                l.ENABLED, 
                l.LOGIN_ATTEMPTS, 
                r.ROLE_NAME, 
                u.USER_ID, 
                u.DISPLAY_NAME, 
                u.MOBILE, 
                u.ENTITY_TYPE 
            FROM LOGIN_T l
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID
            WHERE LOWER(l.LOGIN_EMAIL) = %s
        """, (email,), fetchone=True)

        # SECURITY FIX (user enumeration): this used to return a different
        # message for "no account with this email" ("Account not
        # registered...") vs "wrong password" ("Invalid email address or
        # password."). That difference lets an attacker silently test which
        # email addresses have accounts on your site, one guess at a time,
        # with no rate-limit-triggering login attempt needed. Both cases now
        # return the exact same message and status code.
        if not user:
            return jsonify({'success': False, 'message': 'Invalid email address or password.'}), 401

        if not user.get('ENABLED', True):
            return jsonify({'success': False, 'message': 'Account is disabled. Please contact system administrator.'}), 403

        if user.get('LOGIN_ATTEMPTS', 0) >= 5:
            return jsonify({'success': False, 'message': 'Account locked due to multiple failed login attempts. Contact support.'}), 429

        is_valid = verify_password(password, user['LOGIN_PASSWORD'], user['SALT'], user.get('ITERATIONS', 10000))
        if not is_valid:
            execute_query("UPDATE LOGIN_T SET LOGIN_ATTEMPTS = LOGIN_ATTEMPTS + 1 WHERE LOGIN_ID = %s", (user['LOGIN_ID'],))
            log_security_event('LOGIN_FAILED', 'Failed password verification', login_id=user['LOGIN_ID'])
            return jsonify({'success': False, 'message': 'Invalid email address or password.'}), 401

        execute_query("""
            UPDATE LOGIN_T 
            SET LOGIN_ATTEMPTS = 0, IS_LOGGED_IN = 1, LAST_LOGIN = NOW() 
            WHERE LOGIN_ID = %s
        """, (user['LOGIN_ID'],))

        log_security_event('LOGIN_SUCCESS', 'Successful email login', login_id=user['LOGIN_ID'])

        payload = {
            'loginId': user['LOGIN_ID'],
            'userId': user.get('USER_ID'),
            'email': user['LOGIN_EMAIL'],
            'roleId': user.get('ROLE_ID', 1),
            'roleName': user.get('ROLE_NAME', 'FARMER'),
            'displayName': user.get('DISPLAY_NAME', 'User'),
            'mobile': user.get('MOBILE', '')
        }
        token = generate_jwt(payload)

        return jsonify({
            'success': True,
            'message': 'Login successful!',
            'token': token,
            'user': payload
        }), 200

    except Exception as e:
        err_str = str(e)
        print(f" Login Error: {err_str}")
        # SECURITY FIX: previously returned raw DB error text (including hints
        # like "update DB_PASSWORD in backend/.env") straight to the client in
        # all environments. Detail now only goes to server logs in production;
        # the client gets a generic message so internals aren't exposed.
        if FLASK_ENV == 'development':
            if '1045' in err_str or 'Access denied' in err_str:
                return jsonify({'success': False, 'message': 'Database Error: Access denied for MySQL user. Please update DB_PASSWORD in backend/.env with your MySQL root password.'}), 500
            elif '1049' in err_str or 'Unknown database' in err_str:
                return jsonify({'success': False, 'message': 'Database Error: FISH_FARM_DB does not exist. Please import the schema SQL into MySQL first.'}), 500
            return jsonify({'success': False, 'message': f"Login Error: {err_str}"}), 500
        return jsonify({'success': False, 'message': 'Login failed due to a server error. Please try again shortly.'}), 500

@app.route('/api/auth/send-otp', methods=['POST'])
@limiter.limit("5 per hour")
def send_otp():
    """Generate and email a 6-digit OTP (see mailer.py for why this is email,
    not SMS — real SMS needs a paid gateway account that hasn't been set up)."""
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    clean_phone = ''.join(filter(str.isdigit, phone))

    if not clean_phone or len(clean_phone) != 10:
        return jsonify({'success': False, 'message': 'Invalid phone number. Please enter a valid 10-digit mobile number (e.g., 9876543210).'}), 400

    try:
        user = execute_query("""
            SELECT l.LOGIN_ID, l.ENABLED, l.LOGIN_EMAIL, u.MOBILE 
            FROM USER_T u
            JOIN LOGIN_T l ON u.LOGIN_ID = l.LOGIN_ID
            WHERE u.MOBILE LIKE %s
        """, (f"%{clean_phone}%",), fetchone=True)

        if not user:
            return jsonify({'success': False, 'message': 'No registered user found with this 10-digit phone number. Please sign up first.'}), 404

        if not user.get('ENABLED', True):
            return jsonify({'success': False, 'message': 'Account disabled.'}), 403

        otp_code = str(random.randint(100000, 999999))
        hashed_otp = hash_otp(otp_code)

        execute_query("""
            UPDATE LOGIN_T 
            SET OTP_CODE = %s, OTP_EXPIRES = DATE_ADD(NOW(), INTERVAL 5 MINUTE), OTP_VERIFIED = 0, OTP_ATTEMPTS = 0
            WHERE LOGIN_ID = %s
        """, (hashed_otp, user['LOGIN_ID']))

        log_security_event('OTP_SENT', f"OTP sent to {clean_phone}", login_id=user['LOGIN_ID'])

        print("\n========================================")
        print(f"[OTP GENERATED] Phone: {clean_phone} | OTP Code: {otp_code}")
        print("========================================\n")

        # REAL DELIVERY: actually emails the code now (see mailer.py). If SMTP
        # isn't configured yet, this returns False and just logs to console —
        # it won't break the request, but the user won't receive anything
        # until you set SMTP_HOST/SMTP_USER/SMTP_PASSWORD in .env.
        email_sent = False
        if user.get('LOGIN_EMAIL'):
            email_sent = send_otp_email(user['LOGIN_EMAIL'], otp_code)

        response_body = {
            'success': True,
            'message': (f"OTP sent to your registered email ({user['LOGIN_EMAIL']})!" if email_sent
                        else f"OTP generated. Email delivery is not configured yet — check server logs.")
        }
        if FLASK_ENV == 'development':
            response_body['debugOtp'] = otp_code
        return jsonify(response_body), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f" Send OTP Error: {e}")
        err_msg = f"Failed to send OTP: {str(e)}" if FLASK_ENV == 'development' else 'Failed to send OTP.'
        return jsonify({'success': False, 'message': err_msg}), 500

@app.route('/api/auth/forgot-password', methods=['POST'])
@limiter.limit("5 per hour")
def forgot_password():
    """
    Issue a password-reset token.

    SECURITY FIX — this used to immediately overwrite the user's real
    password with a random 4-digit temp password and return it directly
    in the JSON response, with no verification step at all:

        temp_pw = f"Reset@{random.randint(1000, 9999)}"
        execute_query("UPDATE LOGIN_T SET LOGIN_PASSWORD = %s ...")
        return jsonify({..., 'tempPassword': temp_pw})

    That meant anyone who submitted a victim's email/mobile could take over
    their account on the spot — no email/SMS confirmation required, since
    the new credential was handed back directly in the API response.

    This now generates a random, single-use, time-limited TOKEN (not a
    password), stores it on LOGIN_T.RESET_TOKEN/RESET_EXPIRES (columns that
    already existed in your schema but were never used), and does NOT
    change the password or return anything usable for login. The actual
    password change happens only via POST /api/auth/reset-password, which
    requires that exact token.

    NOTE: this now actually emails the reset link via mailer.py (SMTP).
    If SMTP isn't configured in .env yet, sending is skipped gracefully and
    'debugResetToken' is still returned in development so you can keep
    testing locally without a mail server.
    """
    data = request.get_json() or {}
    identity = data.get('identity', '').strip()

    if not identity:
        return jsonify({'success': False, 'message': 'Please enter your registered Email or 10-digit Mobile number.'}), 400

    clean_phone = ''.join(filter(str.isdigit, identity))
    generic_response = jsonify({
        'success': True,
        'message': 'If an account matches that email or mobile number, password reset instructions have been sent.'
    }), 200

    try:
        if len(clean_phone) == 10:
            user = execute_query("""
                SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.ENABLED, u.MOBILE, u.DISPLAY_NAME
                FROM USER_T u JOIN LOGIN_T l ON u.LOGIN_ID = l.LOGIN_ID
                WHERE u.MOBILE LIKE %s
            """, (f"%{clean_phone}%",), fetchone=True)
        else:
            user = execute_query("""
                SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.ENABLED, u.MOBILE, u.DISPLAY_NAME
                FROM LOGIN_T l LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID
                WHERE LOWER(l.LOGIN_EMAIL) = %s
            """, (identity.lower(),), fetchone=True)

        # Same response whether or not the account exists — avoids confirming
        # to an attacker whether a given email/mobile is a registered account.
        if not user or not user.get('ENABLED', True):
            return generic_response

        reset_token = secrets.token_urlsafe(48)
        execute_query("""
            UPDATE LOGIN_T SET RESET_TOKEN = %s, RESET_EXPIRES = DATE_ADD(NOW(), INTERVAL 30 MINUTE)
            WHERE LOGIN_ID = %s
        """, (reset_token, user['LOGIN_ID']))

        log_security_event('FORGOT_PASSWORD', f"Password reset requested for {user['LOGIN_EMAIL']}", login_id=user['LOGIN_ID'])

        print("\n========================================")
        print(f"[PASSWORD RESET TOKEN] Email: {user['LOGIN_EMAIL']} | Token: {reset_token}")
        print("========================================\n")

        # REAL DELIVERY: actually emails the reset link now. Fails silently
        # (logs only) if SMTP isn't configured — see mailer.py.
        send_password_reset_email(user['LOGIN_EMAIL'], reset_token)

        response_body = {
            'success': True,
            'message': 'If an account matches that email or mobile number, password reset instructions have been sent.'
        }
        if FLASK_ENV == 'development':
            response_body['debugResetToken'] = reset_token
        return jsonify(response_body), 200

    except Exception as e:
        print(f" Forgot Password Error: {e}")
        return jsonify({'success': False, 'message': 'Failed to process password reset.'}), 500


@app.route('/api/auth/reset-password', methods=['POST'])
@limiter.limit("10 per hour")
def reset_password():
    """Complete a password reset — requires the token issued by /forgot-password.
    NEW endpoint: the frontend's reset-password page should call this instead
    of expecting a temp password back from /forgot-password."""
    data = request.get_json() or {}
    token = data.get('token', '').strip()
    new_password = data.get('newPassword', '')

    if not token or not new_password:
        return jsonify({'success': False, 'message': 'Reset token and new password are required.'}), 400
    if len(new_password) < 8:
        return jsonify({'success': False, 'message': 'Password must be at least 8 characters long.'}), 400

    try:
        user = execute_query("""
            SELECT LOGIN_ID, RESET_EXPIRES FROM LOGIN_T WHERE RESET_TOKEN = %s AND ENABLED = 1
        """, (token,), fetchone=True)

        if not user or not user.get('RESET_EXPIRES') or datetime.now() > user['RESET_EXPIRES']:
            return jsonify({'success': False, 'message': 'This reset link is invalid or has expired.'}), 400

        hashed_pw, salt, iterations = hash_password(new_password)
        execute_query("""
            UPDATE LOGIN_T
            SET LOGIN_PASSWORD = %s, SALT = %s, ITERATIONS = %s,
                RESET_TOKEN = NULL, RESET_EXPIRES = NULL, LOGIN_ATTEMPTS = 0
            WHERE LOGIN_ID = %s
        """, (hashed_pw, salt, iterations, user['LOGIN_ID']))

        log_security_event('PASSWORD_RESET', 'Password reset completed via token', login_id=user['LOGIN_ID'])
        return jsonify({'success': True, 'message': 'Password has been reset successfully. You can now log in.'}), 200

    except Exception as e:
        print(f" Reset Password Error: {e}")
        return jsonify({'success': False, 'message': 'Failed to reset password.'}), 500

@app.route('/api/auth/verify-otp', methods=['POST'])
@limiter.limit("10 per hour")
def verify_otp():
    """Verify OTP for registered phone login."""
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    otp = data.get('otp', '').strip()
    clean_phone = ''.join(filter(str.isdigit, phone))

    if not clean_phone or len(clean_phone) != 10 or not otp:
        return jsonify({'success': False, 'message': 'Please enter a valid 10-digit phone number and OTP code.'}), 400

    try:
        user = execute_query("""
            SELECT 
                l.LOGIN_ID, 
                l.LOGIN_EMAIL, 
                l.OTP_CODE, 
                l.OTP_EXPIRES, 
                l.ENABLED, 
                l.ROLE_ID, 
                r.ROLE_NAME, 
                u.USER_ID, 
                u.DISPLAY_NAME, 
                u.MOBILE
            FROM USER_T u
            JOIN LOGIN_T l ON u.LOGIN_ID = l.LOGIN_ID
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            WHERE u.MOBILE LIKE %s
        """, (f"%{clean_phone}%",), fetchone=True)

        if not user:
            return jsonify({'success': False, 'message': 'Registered user not found.'}), 404

        if not user.get('ENABLED', True):
            return jsonify({'success': False, 'message': 'Account disabled.'}), 403

        if not user.get('OTP_EXPIRES') or datetime.now() > user['OTP_EXPIRES']:
            log_security_event('OTP_FAILED', 'Expired OTP', login_id=user['LOGIN_ID'])
            return jsonify({'success': False, 'message': 'OTP has expired or was not requested. Please request a new OTP.'}), 400

        hashed_input = hash_otp(otp)
        if user.get('OTP_CODE') != hashed_input:
            execute_query("UPDATE LOGIN_T SET OTP_ATTEMPTS = OTP_ATTEMPTS + 1 WHERE LOGIN_ID = %s", (user['LOGIN_ID'],))
            log_security_event('OTP_FAILED', 'Invalid OTP entered', login_id=user['LOGIN_ID'])
            return jsonify({'success': False, 'message': 'Invalid OTP code.'}), 401

        execute_query("""
            UPDATE LOGIN_T 
            SET OTP_VERIFIED = 1, OTP_CODE = NULL, OTP_EXPIRES = NULL, OTP_ATTEMPTS = 0, IS_LOGGED_IN = 1, LAST_LOGIN = NOW(), LOGIN_ATTEMPTS = 0
            WHERE LOGIN_ID = %s
        """, (user['LOGIN_ID'],))

        log_security_event('OTP_SUCCESS', 'Successful OTP login', login_id=user['LOGIN_ID'])

        payload = {
            'loginId': user['LOGIN_ID'],
            'userId': user.get('USER_ID'),
            'email': user['LOGIN_EMAIL'],
            'roleId': user.get('ROLE_ID', 1),
            'roleName': user.get('ROLE_NAME', 'FARMER'),
            'displayName': user.get('DISPLAY_NAME', 'User'),
            'mobile': user.get('MOBILE', '')
        }
        token = generate_jwt(payload)

        return jsonify({
            'success': True,
            'message': 'OTP verified successfully!',
            'token': token,
            'user': payload
        }), 200

    except Exception as e:
        print(f" Verify OTP Error: {e}")
        return jsonify({'success': False, 'message': 'Failed to verify OTP.'}), 500

@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_me():
    """Fetch profile of logged-in user."""
    login_id = request.current_user.get('loginId')
    try:
        user = execute_query("""
            SELECT 
                l.LOGIN_ID, 
                l.LOGIN_EMAIL, 
                l.ROLE_ID, 
                l.LAST_LOGIN, 
                r.ROLE_NAME, 
                u.USER_ID, 
                u.DISPLAY_NAME, 
                u.LEGAL_NAME, 
                u.ENTITY_TYPE, 
                u.MOBILE, 
                u.ADDRESS 
            FROM LOGIN_T l
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID
            WHERE l.LOGIN_ID = %s
        """, (login_id,), fetchone=True)

        if not user:
            return jsonify({'success': False, 'message': 'Profile not found.'}), 404

        role_name = user.get('ROLE_NAME') or ('SUPER_ADMIN' if user.get('ROLE_ID') == 1 else 'FARMER')
        display_name = user.get('DISPLAY_NAME') or 'User'

        formatted_user = {
            'loginId': user['LOGIN_ID'],
            'userId': user.get('USER_ID'),
            'email': user['LOGIN_EMAIL'],
            'roleId': user.get('ROLE_ID', 2),
            'roleName': role_name,
            'displayName': display_name,
            'legalName': user.get('LEGAL_NAME', ''),
            'entityType': user.get('ENTITY_TYPE', ''),
            'mobile': user.get('MOBILE', ''),
            'address': user.get('ADDRESS', ''),
            'ROLE_NAME': role_name,
            'ROLE_ID': user.get('ROLE_ID', 2),
            'DISPLAY_NAME': display_name
        }

        return jsonify({'success': True, 'user': formatted_user}), 200
    except Exception as e:
        print(f" Get Profile Error: {e}")
        return jsonify({'success': False, 'message': 'Error fetching profile.'}), 500

@app.route('/api/auth/logout', methods=['POST'])
@token_required
def logout():
    """Log out user."""
    login_id = request.current_user.get('loginId')
    try:
        execute_query("UPDATE LOGIN_T SET IS_LOGGED_IN = 0 WHERE LOGIN_ID = %s", (login_id,))
        log_security_event('LOGOUT', 'User logged out', login_id=login_id)
        return jsonify({'success': True, 'message': 'Logged out successfully.'}), 200
    except Exception as e:
        print(f" Logout Error: {e}")
        return jsonify({'success': False, 'message': 'Logout error.'}), 500

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    # SECURITY FIX: debug=True was hardcoded — Flask's interactive debugger
    # allows arbitrary remote code execution if this is ever reachable from
    # the internet in that state. It's now tied to FLASK_ENV, same as every
    # other environment-sensitive behavior in this file.
    debug_mode = FLASK_ENV == 'development'
    print(f"\n==========================================")
    print(f"[SERVER] SEHDAAR LLP Python Backend running on port {port} (FLASK_ENV={FLASK_ENV})")
    print(f"==========================================\n")
    app.run(host='0.0.0.0', port=port, debug=debug_mode)
