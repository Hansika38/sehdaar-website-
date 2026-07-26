import os
from pathlib import Path
import pymysql
from pymysql.cursors import DictCursor
from dotenv import dotenv_values

ENV_PATH = Path(__file__).parent / '.env'

def get_db_config():
    env_vars = dotenv_values(ENV_PATH)
    return {
        'host': env_vars.get('DB_HOST') or os.getenv('DB_HOST') or 'localhost',
        'port': int(env_vars.get('DB_PORT') or os.getenv('DB_PORT') or 3306),
        'user': env_vars.get('DB_USER') or os.getenv('DB_USER') or 'root',
        'password': env_vars.get('DB_PASSWORD') or os.getenv('DB_PASSWORD') or '',
        'database': env_vars.get('DB_NAME') or os.getenv('DB_NAME') or 'fish_farm_db',
        'cursorclass': DictCursor,
        'autocommit': True
    }

def get_db_connection():
    config = get_db_config()
    return pymysql.connect(**config)

def test_connection():
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 AS test")
            res = cursor.fetchone()
        conn.close()
        return res is not None and res.get('test') == 1
    except Exception as e:
        print(f" Database connection failed: {e}")
        return False

def execute_query(sql, args=None, fetchone=False, fetchall=False):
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
