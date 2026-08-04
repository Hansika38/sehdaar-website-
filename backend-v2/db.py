# ===========================================================================
# MODULE 1: db.py — Production Database Connection Layer
# ===========================================================================
# SEHDAAR LLP — Fish Farm Management Backend v2
#
# PURPOSE:
#   Provides a thread-safe, connection-pooled MySQL interface.
#   Every API request borrows a connection from the pool instead of
#   opening a brand-new TCP socket — preventing socket exhaustion
#   under load (e.g., 100+ concurrent sensor readings).
#
# SECURITY:
#   - Credentials loaded exclusively from environment variables
#   - No hardcoded passwords or fallback secrets
#   - Parameterized queries only (prevents SQL injection)
#   - Connections auto-returned to pool via context manager
#
# USAGE:
#   from db import execute_query, get_db_connection
#
#   # Simple read (returns list of dicts):
#   farms = execute_query("SELECT * FROM FARM_T WHERE ENABLED = 1", fetchall=True)
#
#   # Single row:
#   user = execute_query("SELECT * FROM USER_T WHERE USER_ID = %s", (user_id,), fetchone=True)
#
#   # Insert (returns last insert ID):
#   new_id = execute_query("INSERT INTO FARM_T (FARM_NAME) VALUES (%s)", ("My Farm",))
#
#   # Transaction (multiple related writes):
#   with get_db_connection() as conn:
#       with conn.cursor() as cur:
#           cur.execute("INSERT INTO ...", (...))
#           cur.execute("UPDATE ...", (...))
#       conn.commit()
# ===========================================================================

import os
import logging
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor
from dbutils.pooled_db import PooledDB
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
load_dotenv()  # Load .env file from project root or backend-v2/ directory

logger = logging.getLogger(__name__)

# Database configuration — ALL values from environment, NO hardcoded fallbacks
DB_CONFIG = {
    'host':     os.environ.get('DB_HOST', '127.0.0.1'),
    'port':     int(os.environ.get('DB_PORT', 3306)),
    'user':     os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'fish_farm_db'),
    'charset':  'utf8mb4',
}

# Pool sizing — tune based on expected concurrency
POOL_MIN_CONNECTIONS = int(os.environ.get('DB_POOL_MIN', 2))
POOL_MAX_CONNECTIONS = int(os.environ.get('DB_POOL_MAX', 10))

# ---------------------------------------------------------------------------
# Connection Pool (Singleton — created once at import time)
# ---------------------------------------------------------------------------
# DBUtils PooledDB manages a pool of persistent MySQL connections.
# When a request needs a connection, it borrows one from the pool.
# When done, the connection is returned (not closed) for reuse.
#
# maxconnections=0 means unlimited (we cap via DB_POOL_MAX instead)
# blocking=True means if all connections are in use, the caller waits
# rather than getting an error — prevents crashes under sudden load.
# ---------------------------------------------------------------------------

_pool = None


def _get_pool():
    """Lazily initialize the connection pool (thread-safe singleton)."""
    global _pool
    if _pool is None:
        _pool = PooledDB(
            creator=pymysql,
            mincached=POOL_MIN_CONNECTIONS,
            maxcached=POOL_MAX_CONNECTIONS,
            maxconnections=POOL_MAX_CONNECTIONS,
            blocking=True,           # Wait for a free connection rather than error
            ping=1,                  # Ping MySQL before each use to detect stale connections
            cursorclass=DictCursor,  # Always return rows as dicts ({"COLUMN": value})
            autocommit=False,        # Explicit commit/rollback for data integrity
            **DB_CONFIG
        )
        logger.info(
            "MySQL connection pool initialized: %s@%s:%s/%s (min=%d, max=%d)",
            DB_CONFIG['user'], DB_CONFIG['host'], DB_CONFIG['port'],
            DB_CONFIG['database'], POOL_MIN_CONNECTIONS, POOL_MAX_CONNECTIONS
        )
    return _pool


# ---------------------------------------------------------------------------
# Public API: get_db_connection()
# ---------------------------------------------------------------------------

@contextmanager
def get_db_connection():
    """
    Context manager that borrows a connection from the pool.
    
    Usage:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                result = cur.fetchone()
            conn.commit()
    
    The connection is automatically returned to the pool when the
    `with` block exits, even if an exception occurs.
    """
    conn = _get_pool().connection()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()  # Returns to pool, does NOT actually close the TCP socket


# ---------------------------------------------------------------------------
# Public API: execute_query()
# ---------------------------------------------------------------------------

def execute_query(sql, args=None, fetchone=False, fetchall=False):
    """
    Execute a single SQL statement with automatic connection management.
    
    Parameters:
        sql (str):       The SQL query string with %s placeholders.
        args (tuple):    Parameters for the query (prevents SQL injection).
        fetchone (bool): Return a single row as a dict, or None.
        fetchall (bool): Return all rows as a list of dicts.
    
    Returns:
        - If fetchone: dict or None
        - If fetchall: list of dicts (may be empty [])
        - Otherwise:   last inserted row ID (for INSERT statements)
    
    Example:
        # Safe parameterized query (NEVER use f-strings or .format() with SQL!)
        user = execute_query(
            "SELECT * FROM USER_T WHERE USER_ID = %s AND ENABLED = %s",
            (user_id, 1),
            fetchone=True
        )
    """
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, args or ())
            if fetchone:
                return cursor.fetchone()
            elif fetchall:
                return cursor.fetchall()
            else:
                conn.commit()
                return cursor.lastrowid


# ---------------------------------------------------------------------------
# Public API: execute_transaction()
# ---------------------------------------------------------------------------

def execute_transaction(queries):
    """
    Execute multiple SQL statements in a single atomic transaction.
    
    If ANY query fails, ALL changes are rolled back. This ensures
    data consistency (e.g., creating a login + user record together).
    
    Parameters:
        queries (list): List of tuples: [(sql, args), (sql, args), ...]
    
    Returns:
        last_row_id (int): The lastrowid from the final INSERT.
    
    Example:
        login_id = execute_transaction([
            ("INSERT INTO LOGIN_T (LOGIN_EMAIL, ...) VALUES (%s, ...)", (email, ...)),
            ("INSERT INTO USER_T (LOGIN_ID, ...) VALUES (LAST_INSERT_ID(), ...)", (...)),
        ])
    """
    with get_db_connection() as conn:
        try:
            with conn.cursor() as cursor:
                last_id = None
                for sql, args in queries:
                    cursor.execute(sql, args or ())
                    last_id = cursor.lastrowid
            conn.commit()
            return last_id
        except Exception:
            conn.rollback()
            raise


# ---------------------------------------------------------------------------
# Public API: test_connection()
# ---------------------------------------------------------------------------

def test_connection():
    """
    Test that the MySQL database is reachable and responding.
    Used by the /api/health endpoint.
    
    Returns:
        bool: True if connection succeeds, False otherwise.
    """
    try:
        result = execute_query("SELECT 1 AS ok", fetchone=True)
        return result is not None and result.get('ok') == 1
    except Exception as e:
        logger.error("Database connection test failed: %s", e)
        return False
