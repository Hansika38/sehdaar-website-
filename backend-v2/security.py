# ===========================================================================
# MODULE 2: security.py — Authentication, Authorization & Rate Limiting
# ===========================================================================
# SEHDAAR LLP — Fish Farm Management Backend v2
#
# PURPOSE:
#   Provides all security primitives used across the application:
#   1. Password hashing (PBKDF2-HMAC-SHA512)
#   2. OTP generation & verification (SHA-256 hashed, time-limited)
#   3. JWT token creation & validation
#   4. @token_required decorator — verifies JWT on protected endpoints
#   5. @role_required decorator — enforces RBAC (Farmer/Company/Admin)
#   6. @rate_limit decorator — prevents brute-force attacks on OTP/login
#
# SECURITY FEATURES:
#   - OTP is NEVER returned in API responses (no debugOtp leak)
#   - Passwords use per-user salt + 100,000 PBKDF2 iterations
#   - JWT secret MUST come from environment variable (no fallback)
#   - Rate limiter uses in-memory sliding window (upgradeable to Redis)
#   - Role checks happen at the decorator level, not in business logic
# ===========================================================================

import os
import time
import hashlib
import hmac
import secrets
import logging
import functools
from datetime import datetime, timedelta, timezone
from collections import defaultdict

import jwt
from flask import request, jsonify, g

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
JWT_SECRET = os.environ.get('JWT_SECRET')
if not JWT_SECRET:
    raise EnvironmentError(
        "CRITICAL: JWT_SECRET environment variable is not set. "
        "The backend CANNOT start without a secure JWT secret. "
        "Set it in your .env file: JWT_SECRET=<random-64-char-string>"
    )

JWT_ALGORITHM = 'HS256'
JWT_EXPIRY_HOURS = int(os.environ.get('JWT_EXPIRES_IN_HOURS', 24))

# OTP Configuration
OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 5
OTP_MAX_ATTEMPTS = 5        # Max wrong OTP attempts before lockout
OTP_COOLDOWN_SECONDS = 60   # Minimum seconds between OTP send requests

# Rate Limiting Configuration
RATE_LIMIT_WINDOW_SECONDS = 300   # 5-minute sliding window
RATE_LIMIT_MAX_REQUESTS = {
    'send_otp':   200,   # Max 200 OTP requests per 5 minutes per IP
    'verify_otp': 200,   # Max 200 verify attempts per 5 minutes per IP
    'login':      200,   # Max 200 login attempts per 5 minutes per IP
    'signup':     200,   # Max 200 signup attempts per 5 minutes per IP
    'default':    500,   # General API rate limit per 5 minutes per IP
}


# ===========================================================================
# SECTION 1: PASSWORD HASHING (PBKDF2)
# ===========================================================================

def hash_password(password, salt=None, iterations=100_000):
    """
    Hash a password using PBKDF2-HMAC-SHA512 with a random salt.
    
    Parameters:
        password (str):    The plaintext password.
        salt (str|None):   Hex-encoded salt. If None, a new random salt is generated.
        iterations (int):  Number of PBKDF2 iterations (higher = slower = more secure).
    
    Returns:
        tuple: (hashed_password_hex, salt_hex, iterations)
    
    Why PBKDF2?
        - Industry standard (NIST SP 800-132)
        - Deliberately slow to resist brute-force attacks
        - Each user gets a unique salt, so identical passwords produce different hashes
    """
    if salt is None:
        salt = secrets.token_hex(16)  # 32-char hex string = 16 bytes of randomness
    
    derived_key = hashlib.pbkdf2_hmac(
        'sha512',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        iterations,
        dklen=64  # 64-byte output
    )
    return derived_key.hex(), salt, iterations


def verify_password(password, stored_hash, salt, iterations):
    """
    Verify a plaintext password against a stored PBKDF2 hash.
    
    Returns:
        bool: True if password matches, False otherwise.
    """
    computed_hash, _, _ = hash_password(password, salt=salt, iterations=iterations)
    # Use hmac.compare_digest for timing-safe comparison (prevents timing attacks)
    return hmac.compare_digest(computed_hash, stored_hash)


# ===========================================================================
# SECTION 2: OTP GENERATION & VERIFICATION
# ===========================================================================

def generate_otp():
    """
    Generate a cryptographically secure 6-digit OTP.
    
    Returns:
        str: A 6-digit numeric string (e.g., "482910").
    
    Why secrets.randbelow() instead of random.randint()?
        - `random` module uses a pseudo-random generator (Mersenne Twister)
          that is predictable if the seed is known.
        - `secrets` module uses the OS's cryptographic RNG (/dev/urandom),
          which is suitable for security-sensitive applications.
    """
    otp_number = secrets.randbelow(10 ** OTP_LENGTH)
    return str(otp_number).zfill(OTP_LENGTH)


def hash_otp(otp_code):
    """
    Hash an OTP code using SHA-256 for storage in the database.
    
    We don't store the raw OTP — if the database is compromised,
    the attacker cannot recover valid OTP codes.
    
    Returns:
        str: SHA-256 hex digest of the OTP.
    """
    return hashlib.sha256(otp_code.encode('utf-8')).hexdigest()


def verify_otp(submitted_otp, stored_hash):
    """
    Verify a submitted OTP against the stored SHA-256 hash.
    
    Returns:
        bool: True if OTP matches.
    """
    submitted_hash = hash_otp(submitted_otp)
    return hmac.compare_digest(submitted_hash, stored_hash)


# ===========================================================================
# SECTION 3: JWT TOKEN MANAGEMENT
# ===========================================================================

def create_token(payload_data):
    """
    Create a signed JWT token containing user identity and role.
    
    Parameters:
        payload_data (dict): Must contain at minimum:
            - loginId (int)
            - userId (int)
            - email (str)
            - roleId (int)
            - roleName (str)
    
    Returns:
        str: Encoded JWT token string.
    
    Token Payload Example:
        {
            "loginId": 5,
            "userId": 12,
            "email": "farmer@test.com",
            "roleId": 2,
            "roleName": "FARMER",
            "displayName": "Rajesh Kumar",
            "mobile": "+919876543210",
            "iat": 1722700000,          (issued at)
            "exp": 1722786400           (expires at — 24 hours later)
        }
    """
    now = datetime.now(timezone.utc)
    payload = {
        **payload_data,
        'iat': now,
        'exp': now + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token):
    """
    Decode and validate a JWT token.
    
    Returns:
        dict: The decoded payload if valid.
    
    Raises:
        jwt.ExpiredSignatureError: If the token has expired.
        jwt.InvalidTokenError: If the token is malformed or tampered.
    """
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


# ===========================================================================
# SECTION 4: RATE LIMITER (In-Memory Sliding Window)
# ===========================================================================
# NOTE: This in-memory rate limiter works perfectly for single-server
# deployments. For multi-server deployments behind a load balancer,
# replace this with a Redis-based rate limiter (e.g., flask-limiter + Redis).
# ===========================================================================

class RateLimiter:
    """
    Thread-safe in-memory rate limiter using a sliding window algorithm.
    
    How it works:
        - For each (IP + action) combination, we store a list of timestamps.
        - On each request, we remove timestamps older than the window.
        - If the remaining count >= max_requests, we reject the request.
    
    Example:
        If max_requests=5 and window=300s, a user can make 5 requests
        in any 5-minute sliding window. The 6th request within that
        window is rejected with HTTP 429 Too Many Requests.
    """
    
    def __init__(self):
        self._requests = defaultdict(list)  # key: "ip:action" → [timestamp, ...]
    
    def is_rate_limited(self, identifier, action='default', max_requests=None, window=None):
        """
        Check if a request should be rate-limited.
        
        Parameters:
            identifier (str): Usually the client's IP address.
            action (str):     The action category (e.g., 'send_otp', 'login').
            max_requests (int): Optional override for max allowed requests.
            window (int): Optional override for window size in seconds.
        
        Returns:
            tuple: (is_limited: bool, retry_after_seconds: int)
        """
        key = f"{identifier}:{action}"
        now = time.time()
        max_allowed = max_requests if max_requests is not None else RATE_LIMIT_MAX_REQUESTS.get(action, RATE_LIMIT_MAX_REQUESTS.get('default', 60))
        window_sec = window if window is not None else RATE_LIMIT_WINDOW_SECONDS
        
        # Remove expired timestamps outside the sliding window
        self._requests[key] = [
            ts for ts in self._requests[key] if now - ts < window_sec
        ]
        
        if len(self._requests[key]) >= max_allowed:
            # Calculate when the oldest request in the window will expire
            oldest = min(self._requests[key])
            retry_after = int(window_sec - (now - oldest)) + 1
            return True, retry_after
        
        # Record this request
        self._requests[key].append(now)
        return False, 0
    
    def cleanup(self):
        """Remove stale entries to prevent memory growth. Call periodically."""
        now = time.time()
        stale_keys = [
            key for key, timestamps in self._requests.items()
            if all(now - ts >= RATE_LIMIT_WINDOW_SECONDS for ts in timestamps)
        ]
        for key in stale_keys:
            del self._requests[key]


# Global rate limiter instance
rate_limiter = RateLimiter()


# ===========================================================================
# SECTION 5: FLASK DECORATORS
# ===========================================================================

def get_client_ip():
    """
    Get the real client IP address, handling reverse proxies.
    
    In production behind Nginx/Cloudflare, the real IP is in
    X-Forwarded-For or X-Real-IP headers.
    """
    return (
        request.headers.get('X-Forwarded-For', '').split(',')[0].strip()
        or request.headers.get('X-Real-IP', '')
        or request.remote_addr
        or '0.0.0.0'
    )


def rate_limit(action='default', max_requests=None, window=None, **kwargs):
    """
    Decorator that rate-limits an endpoint.
    
    Usage:
        @app.route('/api/auth/login', methods=['POST'])
        @rate_limit('login', max_requests=5, window=300)
        def login():
            ...
    """
    def decorator(f):
        @functools.wraps(f)
        def wrapper(*args, **func_kwargs):
            client_ip = get_client_ip()
            is_limited, retry_after = rate_limiter.is_rate_limited(
                client_ip, action, max_requests=max_requests, window=window
            )
            if is_limited:
                logger.warning(
                    "Rate limit exceeded: IP=%s, action=%s", client_ip, action
                )
                return jsonify({
                    'success': False,
                    'message': f'Too many requests. Please try again in {retry_after} seconds.',
                    'retryAfter': retry_after
                }), 429
            return f(*args, **func_kwargs)
        return wrapper
    return decorator


def token_required(f):
    """
    Decorator that validates JWT token on protected endpoints.
    
    Extracts the token from:
        1. Authorization header: "Bearer <token>"
        2. Query parameter: ?token=<token>
    
    On success, populates `request.current_user` with decoded JWT payload.
    On failure, returns HTTP 401 Unauthorized.
    
    Usage:
        @app.route('/api/farms/', methods=['GET'])
        @token_required
        def get_farms():
            user = request.current_user
            user_id = user['userId']
            ...
    """
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        token = None
        
        # Extract token from Authorization header
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
        
        # Fallback: extract from query parameter
        if not token:
            token = request.args.get('token')
        
        if not token:
            return jsonify({
                'success': False,
                'message': 'Authentication required. Please provide a valid token.'
            }), 401
        
        try:
            payload = decode_token(token)
            request.current_user = payload
        except jwt.ExpiredSignatureError:
            return jsonify({
                'success': False,
                'message': 'Your session has expired. Please log in again.'
            }), 401
        except jwt.InvalidTokenError:
            return jsonify({
                'success': False,
                'message': 'Invalid authentication token.'
            }), 401
        
        return f(*args, **kwargs)
    return wrapper


def role_required(*allowed_roles):
    """
    Decorator that enforces Role-Based Access Control (RBAC).
    
    Must be used AFTER @token_required (so request.current_user exists).
    
    Parameters:
        *allowed_roles: Role names that are permitted (e.g., 'FARMER', 'ADMIN', 'SUPER_ADMIN').
    
    Usage:
        @app.route('/api/admin/users', methods=['GET'])
        @token_required
        @role_required('ADMIN', 'SUPER_ADMIN')
        def admin_list_users():
            ...
    
    If a FARMER tries to access this endpoint, they get HTTP 403 Forbidden.
    """
    def decorator(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            user = getattr(request, 'current_user', None)
            if not user:
                return jsonify({
                    'success': False,
                    'message': 'Authentication required.'
                }), 401
            
            user_role = (user.get('roleName') or '').upper()
            allowed_upper = [r.upper() for r in allowed_roles]
            
            if user_role not in allowed_upper:
                logger.warning(
                    "RBAC violation: user=%s (role=%s) tried to access %s %s",
                    user.get('email'), user_role, request.method, request.path
                )
                return jsonify({
                    'success': False,
                    'message': 'You do not have permission to access this resource.'
                }), 403
            
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ===========================================================================
# SECTION 6: TENANT ISOLATION HELPERS
# ===========================================================================

def get_user_farm_ids(user_id):
    """
    Get all FARM_IDs owned by a specific user.
    Used for tenant data isolation — farmers only see their own data.
    
    Parameters:
        user_id (int): The USER_ID from the JWT token.
    
    Returns:
        list: List of FARM_ID integers, e.g., [1, 3, 7]
    """
    from db import execute_query  # Deferred import to avoid circular dependency
    
    rows = execute_query(
        "SELECT FARM_ID FROM FARM_T WHERE USER_ID = %s AND ENABLED = 1",
        (user_id,),
        fetchall=True
    )
    return [r['FARM_ID'] for r in rows] if rows else []


def build_farm_filter(user):
    """
    Build a SQL WHERE clause fragment for tenant isolation.
    
    For ADMIN/SUPER_ADMIN: returns empty string (see all data).
    For FARMER/SUPPLIER: returns "AND FARM_ID IN (1, 3, 7)".
    
    Parameters:
        user (dict): The decoded JWT payload (request.current_user).
    
    Returns:
        tuple: (sql_fragment, params_tuple)
    
    Usage:
        filter_sql, filter_params = build_farm_filter(request.current_user)
        query = f"SELECT * FROM POND_T WHERE ENABLED = 1 {filter_sql}"
        ponds = execute_query(query, filter_params, fetchall=True)
    """
    role = (user.get('roleName') or '').upper()
    
    # Admins see everything
    if role in ('ADMIN', 'SUPER_ADMIN'):
        return '', ()
    
    # Everyone else is scoped to their own farms
    farm_ids = get_user_farm_ids(user.get('userId'))
    if not farm_ids:
        # User owns no farms — return impossible condition (shows nothing)
        return 'AND 1 = 0', ()
    
    placeholders = ', '.join(['%s'] * len(farm_ids))
    return f'AND FARM_ID IN ({placeholders})', tuple(farm_ids)
