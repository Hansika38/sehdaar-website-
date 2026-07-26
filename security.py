import os
import hashlib
import secrets
from datetime import datetime, timezone, timedelta
import jwt
from functools import wraps
from flask import request, jsonify
from dotenv import load_dotenv

load_dotenv(override=True)

JWT_SECRET = os.getenv('JWT_SECRET', 'sehdaar_python_jwt_secret_key_2026_super_secure')
JWT_EXPIRES_IN_HOURS = int(os.getenv('JWT_EXPIRES_IN_HOURS', 24))

def hash_password(password: str, salt: str = None, iterations: int = 10000):
    """Hash password using PBKDF2 with HMAC SHA512 matching LOGIN_T schema."""
    if not salt:
        salt = secrets.token_hex(16)
    derived_key = hashlib.pbkdf2_hmac('sha512', password.encode('utf-8'), salt.encode('utf-8'), iterations, dklen=64)
    return derived_key.hex(), salt, iterations

def verify_password(password: str, stored_hash: str, salt: str, iterations: int = 10000) -> bool:
    """Verify plain password against stored hash and salt."""
    try:
        computed_hash, _, _ = hash_password(password, salt, iterations)
        return secrets.compare_digest(computed_hash, stored_hash)
    except Exception:
        return False

def hash_otp(otp: str) -> str:
    """Hash 6-digit OTP code using SHA256."""
    return hashlib.sha256(str(otp).encode('utf-8')).hexdigest()

def generate_jwt(payload: dict) -> str:
    """Generate JWT Token with expiration."""
    exp = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRES_IN_HOURS)
    payload_copy = payload.copy()
    payload_copy['exp'] = exp
    return jwt.encode(payload_copy, JWT_SECRET, algorithm='HS256')

def decode_jwt(token: str) -> dict:
    """Decode and validate JWT Token."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except Exception:
        return None

def token_required(f):
    """Decorator to enforce JWT token authorization on API routes."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        elif 'token' in request.args:
            token = request.args.get('token')
        
        if not token:
            return jsonify({'success': False, 'message': 'Authentication token required.'}), 401
            
        decoded = decode_jwt(token)
        if not decoded:
            return jsonify({'success': False, 'message': 'Invalid or expired token.'}), 403
            
        request.current_user = decoded
        return f(*args, **kwargs)
    return decorated
