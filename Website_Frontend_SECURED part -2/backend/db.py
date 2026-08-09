"""
db.py — Database Connection Manager
====================================
Connects the Flask backend to MySQL database.

LOCAL DEVELOPMENT:
  Reads credentials from backend/.env file
  DB_HOST=127.0.0.1, DB_USER=root, etc.

CLOUD DEPLOYMENT (Railway + PlanetScale/Clever Cloud):
  Railway sets environment variables automatically.
  The code reads os.getenv() which Railway populates
  from your "Variables" settings tab.

  Required variables on Railway:
    DB_HOST      → your cloud MySQL host
    DB_PORT      → usually 3306
    DB_USER      → your cloud DB username
    DB_PASSWORD  → your cloud DB password
    DB_NAME      → fish_farm_db (or whatever you named it)
    DB_SSL       → true  (set this on PlanetScale/Clever Cloud)
    JWT_SECRET   → any long random string

HOW IT WORKS:
  Every API call → execute_query() → opens a fresh MySQL connection
  → runs the SQL → closes connection → returns result as dict
"""

import os
import ssl
from pathlib import Path
import pymysql
from pymysql.cursors import DictCursor

# LOW-PRIORITY FIX: previously every execute_query() call opened a brand-new
# MySQL connection and closed it immediately after. Under concurrent load
# (e.g. many devices/users hitting the API at once) that can exhaust MySQL's
# max_connections fast, since each request pays a full new-connection cost.
# DBUtils.PooledDB reuses a small pool of connections instead. Falls back to
# the old per-request-connection behavior automatically if DBUtils isn't
# installed yet, so this can't break a deploy that hasn't run `pip install`.
try:
    from dbutils.pooled_db import PooledDB
    _HAS_POOL = True
except ImportError:
    _HAS_POOL = False
    print("NOTE: DBUtils not installed — falling back to a new connection per "
          "query. Run `pip install DBUtils` and redeploy to enable pooling.")

# Load .env file only if it exists (not needed on Railway — it uses env vars)
try:
    from dotenv import dotenv_values
    ENV_PATH = Path(__file__).parent / '.env'
    _env_file = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
except Exception:
    _env_file = {}


def _env(key, default=''):
    """Read from .env file first, then fall back to system environment variable."""
    return _env_file.get(key) or os.getenv(key) or default


def get_db_config():
    """
    Build the PyMySQL connection config dict.
    Automatically enables SSL when DB_SSL=true is set
    (required for PlanetScale and some cloud MySQL providers).
    """
    use_ssl = _env('DB_SSL', 'false').lower() == 'true'

    config = {
        'host':     _env('DB_HOST', 'localhost'),
        'port':     int(_env('DB_PORT', '3306')),
        'user':     _env('DB_USER', 'root'),
        'password': _env('DB_PASSWORD', ''),
        'database': _env('DB_NAME', 'fish_farm_db'),
        'cursorclass': DictCursor,
        'autocommit': True,
        'connect_timeout': 10,
        # BUG FIX: charset was never set, so PyMySQL fell back to a default
        # that doesn't match the table's utf8mb4 charset — this is why
        # special characters like the degree symbol (°C) were coming back
        # as "??C". Table charset alone isn't enough; the connection has to
        # explicitly negotiate utf8mb4 too.
        'charset': 'utf8mb4',
    }

    # Enable SSL for cloud databases (PlanetScale requires this)
    if use_ssl:
        config['ssl'] = {'ssl_disabled': False}

    return config


_pool = None


def _get_pool():
    global _pool
    if _pool is None:
        _pool = PooledDB(
            creator=pymysql,
            maxconnections=int(_env('DB_POOL_MAX', '10')),
            mincached=int(_env('DB_POOL_MIN', '2')),
            blocking=True,
            ping=1,  # validate a cached connection before handing it out; reconnect if dropped
            **get_db_config(),
        )
    return _pool


def get_db_connection():
    """Open and return a MySQL connection (pooled when DBUtils is available)."""
    if _HAS_POOL:
        return _get_pool().connection()
    return pymysql.connect(**get_db_config())


def test_connection():
    """
    Test if the database is reachable.
    Called on startup — logs success or failure to console.
    Returns True if connected, False if not.
    """
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 AS test")
            res = cursor.fetchone()
        conn.close()
        connected = res is not None and res.get('test') == 1
        if connected:
            print(f"✅ Database connected: {_env('DB_HOST')} / {_env('DB_NAME')}")
        return connected
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


def execute_query(sql, args=None, fetchone=False, fetchall=False):
    """
    Execute a SQL query and return results.

    Parameters:
      sql      — The SQL string, use %s for parameters
      args     — Tuple of values to substitute for %s
      fetchone — Return a single row as dict
      fetchall — Return all rows as list of dicts

    Returns:
      fetchone=True  → dict (one row) or None
      fetchall=True  → list of dicts (all rows) or []
      default        → lastrowid (int) — useful after INSERT

    Example:
      staff = execute_query("SELECT * FROM STAFF_T WHERE FARM_ID=%s",
                            (farm_id,), fetchall=True)
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, args if args is not None else ())
            if fetchone:
                return cursor.fetchone()
            elif fetchall:
                return cursor.fetchall()
            else:
                return cursor.lastrowid
    finally:
        conn.close()
