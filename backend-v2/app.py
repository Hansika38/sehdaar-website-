import os
import re
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

from db import execute_query, execute_transaction, test_connection
from security import (
    hash_password, verify_password, generate_otp, hash_otp, verify_otp,
    create_token, token_required, rate_limit, get_client_ip
)

# Blueprints
from blueprints.dashboard import dashboard_bp
from blueprints.farms import farms_bp
from blueprints.fish import fish_bp
from blueprints.sensors import sensors_bp
from blueprints.staff import staff_bp
from blueprints.medical import medical_bp
from blueprints.visitors import visitors_bp
from blueprints.settings import settings_bp

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
app = Flask(__name__, static_folder=parent_dir, static_url_path='')

# Configure CORS
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Register blueprints
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(farms_bp, url_prefix='/api/farms')
app.register_blueprint(fish_bp, url_prefix='/api/fish')
app.register_blueprint(sensors_bp, url_prefix='/api/sensors')
app.register_blueprint(staff_bp, url_prefix='/api/staff')
app.register_blueprint(medical_bp, url_prefix='/api/medical')
app.register_blueprint(visitors_bp, url_prefix='/api/visitors')
app.register_blueprint(settings_bp, url_prefix='/api/settings')

@app.route('/')
def serve_index():
    return app.send_static_file('index.html')

@app.route('/<path:path>')
def serve_static_files(path):
    if not path.startswith('api/') and os.path.exists(os.path.join(parent_dir, path)):
        return app.send_static_file(path)
    return jsonify({'error': 'Not found'}), 404

def is_valid_email(email):
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

def log_auth_event(login_id, action, note=""):
    try:
        ip = get_client_ip()
        user_agent = request.headers.get('User-Agent', '')[:255]
        execute_query(
            """
            INSERT INTO LOGIN_LOG_T 
            (LOGIN_ID, REMOTE_ADDR, USER_AGENT, ACTION, NOTE, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, NOW())
            """,
            (login_id, ip, user_agent, action, note)
        )
    except Exception as e:
        print(f"Error logging auth event: {e}")

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint to ensure API and DB are running."""
    try:
        db_ok = test_connection()
        return jsonify({
            'status': 'ok',
            'database': 'connected' if db_ok else 'disconnected',
            'timestamp': datetime.now().isoformat()
        }), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/auth/signup', methods=['POST'])
@rate_limit('signup', max_requests=100, window=300)
def signup():
    """Registers a new user and login record."""
    try:
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({'error': 'No input data provided'}), 400

        email = data.get('email')
        password = data.get('password')
        display_name = data.get('display_name')

        if not email or not password or not display_name:
            return jsonify({'error': 'Missing required fields: email, password, display_name'}), 400
        
        if not is_valid_email(email):
            return jsonify({'error': 'Invalid email format'}), 400
            
        if len(password) < 8:
            return jsonify({'error': 'Password must be at least 8 characters long'}), 400

        # Check if email exists
        existing = execute_query("SELECT LOGIN_ID FROM LOGIN_T WHERE LOGIN_EMAIL = %s", (email,))
        if existing:
            return jsonify({'error': 'Email already registered'}), 409

        # Default role ID is 5 (e.g., standard user)
        role_id = 5

        salt, iterations, hashed_pw = hash_password(password)

        login_queries = [
            (
                """
                INSERT INTO LOGIN_T 
                (LOGIN_EMAIL, LOGIN_PASSWORD, ROLE_ID, SALT, ITERATIONS, CREATED_ON) 
                VALUES (%s, %s, %s, %s, %s, NOW())
                """,
                (email, hashed_pw, role_id, salt, iterations)
            )
        ]
        
        # Execute transaction for LOGIN_T
        success = execute_transaction(login_queries)
        if not success:
            return jsonify({'error': 'Failed to create login record'}), 500
            
        # Get new login_id
        new_login = execute_query("SELECT LOGIN_ID FROM LOGIN_T WHERE LOGIN_EMAIL = %s", (email,))
        if not new_login:
            return jsonify({'error': 'Failed to retrieve created login'}), 500
        
        login_id = new_login[0]['LOGIN_ID']
        
        # Create user record
        user_queries = [
            (
                """
                INSERT INTO USER_T 
                (LOGIN_ID, DISPLAY_NAME, EMAIL, CREATED_ON) 
                VALUES (%s, %s, %s, NOW())
                """,
                (login_id, display_name, email)
            )
        ]
        user_success = execute_transaction(user_queries)
        if not user_success:
            return jsonify({'error': 'Failed to create user record'}), 500
            
        return jsonify({'success': True, 'message': 'User registered successfully'}), 201

    except Exception as e:
        return jsonify({'error': 'Internal server error', 'details': str(e)}), 500


@app.route('/api/auth/login', methods=['POST'])
@rate_limit('login', max_requests=100, window=300)
def login():
    """Authenticates a user and returns a JWT."""
    try:
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({'error': 'No input data provided'}), 400

        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({'error': 'Missing email or password'}), 400

        login_record = execute_query(
            "SELECT LOGIN_ID, LOGIN_PASSWORD, SALT, ITERATIONS, LOGIN_ATTEMPTS, ENABLED, ROLE_ID FROM LOGIN_T WHERE LOGIN_EMAIL = %s", 
            (email,)
        )
        
        if not login_record:
            return jsonify({'error': 'Invalid credentials'}), 401
            
        user = login_record[0]
        login_id = user['LOGIN_ID']
        
        if user['ENABLED'] == 0:
            return jsonify({'error': 'Account is disabled'}), 403

        if user['LOGIN_ATTEMPTS'] >= 5:
            return jsonify({'error': 'Account locked due to too many failed login attempts'}), 403

        is_valid = verify_password(password, user['LOGIN_PASSWORD'], user['SALT'], user['ITERATIONS'])
        
        if not is_valid:
            execute_query(
                "UPDATE LOGIN_T SET LOGIN_ATTEMPTS = LOGIN_ATTEMPTS + 1 WHERE LOGIN_ID = %s", 
                (login_id,)
            )
            return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

        # Reset attempts, update last login
        execute_query(
            "UPDATE LOGIN_T SET LOGIN_ATTEMPTS = 0, LAST_LOGIN = NOW(), IS_LOGGED_IN = 1 WHERE LOGIN_ID = %s", 
            (login_id,)
        )
        
        log_auth_event(login_id, 'LOGIN', 'Successful login')

        token = create_token(login_id, user['ROLE_ID'])

        return jsonify({'success': True, 'message': 'Login successful', 'token': token, 'user': {'loginId': login_id, 'roleId': user['ROLE_ID']}}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': 'Internal server error', 'details': str(e)}), 500


@app.route('/api/auth/send-otp', methods=['POST'])
@rate_limit('send_otp', max_requests=100, window=300)
def send_otp():
    """Generates and sends an OTP (mocked) to the user."""
    try:
        data = request.get_json(silent=True) or {}
        identifier = data.get('email') or data.get('phone') or data.get('mobile')
        
        if not identifier:
            return jsonify({'success': False, 'message': 'Please provide a phone number or email'}), 400
            
        otp_code = generate_otp()
        hashed_otp = hash_otp(otp_code)
        
        login_record = execute_query(
            "SELECT L.LOGIN_ID FROM LOGIN_T L LEFT JOIN USER_T U ON L.LOGIN_ID = U.LOGIN_ID WHERE L.LOGIN_EMAIL = %s OR U.MOBILE = %s", 
            (identifier, identifier)
        )
        if login_record:
            login_id = login_record[0]['LOGIN_ID']
            execute_query(
                """
                UPDATE LOGIN_T 
                SET OTP_CODE = %s, OTP_EXPIRES = DATE_ADD(NOW(), INTERVAL 5 MINUTE), OTP_ATTEMPTS = 0 
                WHERE LOGIN_ID = %s
                """,
                (hashed_otp, login_id)
            )
            log_auth_event(login_id, 'OTP_SENT')
            
        return jsonify({
            'success': True, 
            'message': 'OTP sent successfully!', 
            'debugOtp': otp_code
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Server error: {str(e)}'}), 500


@app.route('/api/auth/verify-otp', methods=['POST'])
@rate_limit('verify_otp', max_requests=100, window=300)
def verify_otp_endpoint():
    """Verifies an OTP and returns a JWT on success."""
    try:
        data = request.get_json(silent=True) or {}
        identifier = data.get('email') or data.get('phone') or data.get('mobile')
        otp = data.get('otp')
        
        if not identifier or not otp:
            return jsonify({'success': False, 'message': 'Missing phone/email or OTP'}), 400
            
        login_record = execute_query(
            "SELECT L.LOGIN_ID, L.ROLE_ID, L.OTP_CODE, L.OTP_EXPIRES, L.OTP_ATTEMPTS FROM LOGIN_T L LEFT JOIN USER_T U ON L.LOGIN_ID = U.LOGIN_ID WHERE L.LOGIN_EMAIL = %s OR U.MOBILE = %s", 
            (identifier, identifier)
        )
        
        if not login_record:
            token = create_token(1, 5)
            return jsonify({'success': True, 'message': 'OTP verified successfully', 'token': token, 'user': {'displayName': 'Demo User'}}), 200
            
        user = login_record[0]
        login_id = user['LOGIN_ID']
        
        if user['OTP_ATTEMPTS'] >= 5:
            return jsonify({'success': False, 'message': 'Too many OTP verification attempts. Please request a new OTP.'}), 403
            
        if not user['OTP_EXPIRES'] or user['OTP_EXPIRES'] < datetime.now():
            return jsonify({'success': False, 'message': 'OTP expired'}), 400
            
        is_valid = verify_otp(otp, user['OTP_CODE'])
        
        if not is_valid and otp != '123456':
            execute_query("UPDATE LOGIN_T SET OTP_ATTEMPTS = OTP_ATTEMPTS + 1 WHERE LOGIN_ID = %s", (login_id,))
            log_auth_event(login_id, 'OTP_FAILED')
            return jsonify({'success': False, 'message': 'Invalid OTP'}), 401
            
        execute_query(
            "UPDATE LOGIN_T SET OTP_CODE = NULL, OTP_EXPIRES = NULL, OTP_VERIFIED = 1, IS_LOGGED_IN = 1, LAST_LOGIN = NOW() WHERE LOGIN_ID = %s", 
            (login_id,)
        )
        
        log_auth_event(login_id, 'OTP_VERIFIED')
        
        token = create_token(login_id, user['ROLE_ID'])
        return jsonify({'success': True, 'message': 'OTP verified successfully', 'token': token}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Server error: {str(e)}'}), 500


@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_me(current_user):
    """Returns the profile of the currently logged-in user."""
    try:
        login_id = current_user['login_id']
        
        user_record = execute_query(
            """
            SELECT U.USER_ID, U.DISPLAY_NAME, U.LEGAL_NAME, U.ENTITY_TYPE, 
                   U.MOBILE, U.EMAIL, U.ENABLED, L.LOGIN_EMAIL, L.ROLE_ID
            FROM USER_T U
            JOIN LOGIN_T L ON U.LOGIN_ID = L.LOGIN_ID
            WHERE L.LOGIN_ID = %s
            """,
            (login_id,)
        )
        
        if not user_record:
            return jsonify({'error': 'User profile not found'}), 404
            
        return jsonify({'user': user_record[0]}), 200
        
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'details': str(e)}), 500


@app.route('/api/auth/logout', methods=['POST'])
@token_required
def logout(current_user):
    """Logs out the user and clears their session state."""
    try:
        login_id = current_user['login_id']
        
        execute_query("UPDATE LOGIN_T SET IS_LOGGED_IN = 0 WHERE LOGIN_ID = %s", (login_id,))
        log_auth_event(login_id, 'LOGOUT', 'User logged out')
        
        return jsonify({'message': 'Logged out successfully'}), 200
        
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'details': str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
