import os
import random
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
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

load_dotenv(override=True)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Register Blueprints
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(farms_bp, url_prefix='/api/farms')
app.register_blueprint(fish_bp, url_prefix='/api/fish')
app.register_blueprint(medical_bp, url_prefix='/api/medical')
app.register_blueprint(sensors_bp, url_prefix='/api/sensors')
app.register_blueprint(settings_bp, url_prefix='/api/settings')
app.register_blueprint(staff_bp, url_prefix='/api/staff')
app.register_blueprint(visitors_bp, url_prefix='/api/visitors')

def log_security_event(event_type, details, login_id=None, ip_address=None):
    """Log security and auth events into SECURITY_LOG_T."""
    try:
        if not ip_address:
            ip_address = request.remote_addr
        execute_query("""
            INSERT INTO SECURITY_LOG_T (EVENT_TYPE, DETAILS, LOGIN_ID, IP_ADDRESS, TIMESTAMP)
            VALUES (%s, %s, %s, %s, NOW())
        """, (event_type, details, login_id, ip_address))
    except Exception as e:
        print(f" Failed to log security event: {e}")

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

@app.route('/api/auth/signup', methods=['POST'])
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
    if clean_mobile:
        existing_mobile = execute_query("SELECT USER_ID FROM USER_T WHERE MOBILE LIKE %s", (f"%{clean_mobile}%",), fetchone=True)
        if existing_mobile:
            return jsonify({'success': False, 'message': 'Account with this mobile number already exists.'}), 409

    try:
        hashed_pw, salt, iterations = hash_password(password)
        login_id = execute_query("""
            INSERT INTO LOGIN_T (LOGIN_EMAIL, LOGIN_PASSWORD, ROLE_ID, SALT, ITERATIONS, ENABLED, CREATED_ON)
            VALUES (%s, %s, 1, %s, %s, 1, NOW())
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

        if not user:
            return jsonify({'success': False, 'message': 'Account not registered. Please create an account first.'}), 401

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
        if '1045' in err_str or 'Access denied' in err_str:
            return jsonify({'success': False, 'message': 'Database Error: Access denied for MySQL user. Please update DB_PASSWORD in backend/.env with your MySQL root password.'}), 500
        elif '1049' in err_str or 'Unknown database' in err_str:
            return jsonify({'success': False, 'message': 'Database Error: FISH_FARM_DB does not exist. Please import final.schema.dikhana 2.sql into MySQL first.'}), 500
        return jsonify({'success': False, 'message': f"Login Error: {err_str}"}), 500

@app.route('/api/auth/send-otp', methods=['POST'])
def send_otp():
    """Send OTP to registered phone number."""
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    clean_phone = ''.join(filter(str.isdigit, phone))

    if not clean_phone:
        return jsonify({'success': False, 'message': 'Please provide a valid phone number.'}), 400

    try:
        user = execute_query("""
            SELECT l.LOGIN_ID, l.ENABLED, u.MOBILE 
            FROM USER_T u
            JOIN LOGIN_T l ON u.LOGIN_ID = l.LOGIN_ID
            WHERE u.MOBILE LIKE %s
        """, (f"%{clean_phone}%",), fetchone=True)

        if not user:
            return jsonify({'success': False, 'message': 'No registered user found with this phone number. Please sign up first.'}), 404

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

        return jsonify({
            'success': True,
            'message': f"OTP sent successfully to {phone}!",
            'debugOtp': otp_code
        }), 200

    except Exception as e:
        print(f" Send OTP Error: {e}")
        return jsonify({'success': False, 'message': 'Failed to send OTP.'}), 500

@app.route('/api/auth/verify-otp', methods=['POST'])
def verify_otp():
    """Verify OTP for registered phone login."""
    data = request.get_json() or {}
    phone = data.get('phone', '').strip()
    otp = data.get('otp', '').strip()
    clean_phone = ''.join(filter(str.isdigit, phone))

    if not clean_phone or not otp:
        return jsonify({'success': False, 'message': 'Please provide phone number and OTP.'}), 400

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

        return jsonify({'success': True, 'user': user}), 200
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
    print(f"\n==========================================")
    print(f"🚀 SEHDAAR LLP Python Backend running on port {port}")
    print(f"==========================================\n")
    app.run(host='0.0.0.0', port=port, debug=True)
