import sys
from db import get_db_connection
from security import hash_password

def seed_default_users():
    """Initializes standard test accounts in LOGIN_T & USER_T with hashed PBKDF2 passwords."""
    print('--- Initializing / Seeding Default Auth Users (Python) ---')
    default_users = [
        {'email': 'admin@sehdaar.com', 'password': 'Password123!', 'role_id': 1, 'name': 'Sehdaar Super Admin', 'mobile': '9876543210'},
        {'email': 'testadmin@fishfarm.test', 'password': 'Password123!', 'role_id': 1, 'name': 'Test Admin User', 'mobile': '9876543210'},
        {'email': 'testsupplier@fishfarm.test', 'password': 'Password123!', 'role_id': 2, 'name': 'Test Supplier Co.', 'mobile': '9876543211'},
    ]
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        for u in default_users:
            email = u['email'].lower()
            cursor.execute("SELECT LOGIN_ID FROM LOGIN_T WHERE LOWER(LOGIN_EMAIL) = %s", (email,))
            existing = cursor.fetchone()
            hashed_pw, salt, iterations = hash_password(u['password'])
            if existing:
                login_id = existing['LOGIN_ID']
                cursor.execute("""UPDATE LOGIN_T 
                               SET LOGIN_PASSWORD = %s, SALT = %s, ITERATIONS = %s, ENABLED = 1, LOGIN_ATTEMPTS = 0
                               WHERE LOGIN_ID = %s""", (hashed_pw, salt, iterations, login_id))
                print(f" Updated credentials for: {email}")
                cursor.execute("SELECT USER_ID FROM USER_T WHERE LOGIN_ID = %s", (login_id,))
                user_prof = cursor.fetchone()
                if user_prof:
                    cursor.execute("UPDATE USER_T SET DISPLAY_NAME = %s, MOBILE = %s WHERE LOGIN_ID = %s", (u['name'], u['mobile'], login_id))
                else:
                    cursor.execute("INSERT INTO USER_T (LOGIN_ID, DISPLAY_NAME, ENTITY_TYPE, MOBILE, CREATED_ON) VALUES (%s, %s, 'INDIVIDUAL', %s, NOW())", (login_id, u['name'], u['mobile']))
            else:
                cursor.execute("INSERT INTO LOGIN_T (LOGIN_EMAIL, LOGIN_PASSWORD, ROLE_ID, SALT, ITERATIONS, ENABLED, CREATED_ON) VALUES (%s, %s, %s, %s, %s, 1, NOW())", (email, hashed_pw, u['role_id'], salt, iterations))
                login_id = cursor.lastrowid
                cursor.execute("INSERT INTO USER_T (LOGIN_ID, DISPLAY_NAME, ENTITY_TYPE, MOBILE, CREATED_ON) VALUES (%s, %s, 'INDIVIDUAL', %s, NOW())", (login_id, u['name'], u['mobile']))
                print(f" Created user: {email}")
        conn.close()
        print('\n Seed users initialized successfully!')
        print('You can log in with:')
        print(' - Email: admin@sehdaar.com / Password: Password123!')
        print(' - Phone: 9876543210 (Send OTP)')
    except Exception as e:
        print(f" Error seeding users: {e}")
        sys.exit(1)

if __name__ == '__main__':
    seed_default_users()
