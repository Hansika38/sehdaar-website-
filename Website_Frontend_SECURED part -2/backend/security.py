import os
import hashlib
import secrets
from datetime import datetime, timezone, timedelta
import jwt
from functools import wraps
from flask import request, jsonify
from dotenv import load_dotenv

load_dotenv(override=True)

# SECURITY FIX: the old code had a hardcoded fallback secret
# ('sehdaar_python_jwt_secret_key_2026_super_secure') baked into source.
# If JWT_SECRET was ever unset, every token got signed with that fixed,
# now-public string — anyone reading the source could forge a valid login
# token for any user. The app now refuses to start without a real secret
# outside local development.
FLASK_ENV = os.getenv('FLASK_ENV', 'production')
JWT_SECRET = os.getenv('JWT_SECRET')
if not JWT_SECRET:
    if FLASK_ENV == 'development':
        JWT_SECRET = secrets.token_hex(32)
        print("WARNING: JWT_SECRET not set — using a temporary dev-only secret "
              "(regenerated on every restart). Set JWT_SECRET in backend/.env for "
              "anything persistent.")
    else:
        raise RuntimeError(
            "JWT_SECRET is not set. Refusing to start outside FLASK_ENV=development "
            "with no signing secret. Generate one with: "
            "python -c \"import secrets; print(secrets.token_hex(32))\" "
            "and set it in backend/.env."
        )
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
        # SECURITY FIX: removed the ?token=... query-string fallback. URLs get
        # written to server access logs, browser history, and Referer headers —
        # a token passed that way can leak through any of those. Header only.
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]

        if not token:
            return jsonify({'success': False, 'message': 'Authentication token required.'}), 401

        decoded = decode_jwt(token)
        if not decoded:
            return jsonify({'success': False, 'message': 'Invalid or expired token.'}), 403

        # SECURITY FIX: previously, disabling a user's account had no effect
        # until their existing JWT naturally expired (up to 24 hours later).
        # Now every authenticated request re-checks LOGIN_T.ENABLED, so a
        # disabled/offboarded account is locked out immediately.
        try:
            from db import execute_query
            account = execute_query(
                "SELECT ENABLED FROM LOGIN_T WHERE LOGIN_ID = %s",
                (decoded.get('loginId'),), fetchone=True
            )
            if not account or not account.get('ENABLED', 0):
                return jsonify({'success': False, 'message': 'Account disabled. Contact an administrator.'}), 403
        except Exception as e:
            # If the DB check itself fails (e.g. transient connection issue),
            # fail closed on auth rather than silently letting the request through.
            print(f" token_required account-status check failed: {e}")
            return jsonify({'success': False, 'message': 'Unable to verify account status. Please try again.'}), 503

        request.current_user = decoded
        return f(*args, **kwargs)
    return decorated

def role_required(*allowed_roles):
    """Decorator to enforce role-based access control on endpoints."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(request, 'current_user') or not request.current_user:
                return jsonify({'success': False, 'message': 'Authentication required.'}), 401

            user_role = str(request.current_user.get('roleName') or request.current_user.get('ROLE_NAME') or '').upper()
            allowed_upper = [r.upper() for r in allowed_roles]

            # SECURITY FIX: this used to also allow through anyone with
            # roleId == 1, regardless of what role was actually required.
            # Combined with the signup bug (every new user got roleId 1),
            # that meant @role_required('SUPER_ADMIN') let EVERY signed-up
            # user through — the check was decorative. Role name is now the
            # only thing that matters here.
            if user_role not in allowed_upper:
                return jsonify({'success': False, 'message': f'Access denied. Required role: {", ".join(allowed_roles)}'}), 403

            return f(*args, **kwargs)
        return decorated
    return decorator

def get_user_role_context(user_ctx: dict):
    """Extract role category, user_id, and staff_id from decoded user context."""
    user_ctx = user_ctx or {}
    role_name = str(user_ctx.get('roleName') or user_ctx.get('ROLE_NAME') or '').upper()

    # SECURITY FIX: previously also treated roleId == 1 as SUPER_ADMIN even
    # if the role name said otherwise — removed for the same reason as above.
    if role_name in ('SUPER_ADMIN', 'ADMIN'):
        category = 'SUPER_ADMIN'
    else:
        category = 'USER'

    user_id = user_ctx.get('userId') or user_ctx.get('USER_ID')
    staff_id = user_ctx.get('staffId') or user_ctx.get('STAFF_ID')
    return category, user_id, staff_id


def is_admin(user_ctx: dict) -> bool:
    """True if the current user's role is SUPER_ADMIN — used to let admins
    bypass per-user ownership checks (e.g. deleting any farm/pond/device),
    while everyone else can only touch their own records."""
    role_name = str((user_ctx or {}).get('roleName') or (user_ctx or {}).get('ROLE_NAME') or '').upper()
    return role_name == 'SUPER_ADMIN'

