from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required
from datetime import date, datetime

settings_bp = Blueprint('settings', __name__)

def serialize_datetime(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return obj

@settings_bp.route('/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    """Get full user profile from USER_T + LOGIN_T + LOGIN_ROLE_T."""
    try:
        user_id = current_user['user_id']
        
        query = """
            SELECT u.*, l.LOGIN_ID, l.USERNAME, l.LAST_LOGIN, 
                   r.ROLE_ID, r.ROLE_NAME, r.DESCRIPTION as ROLE_DESCRIPTION
            FROM USER_T u
            JOIN LOGIN_T l ON u.USER_ID = l.USER_ID
            JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            WHERE u.USER_ID = %s
        """
        
        users = execute_query(query, (user_id,))
        if not users:
            return jsonify({'error': 'User not found'}), 404
            
        user = users[0]
        for k, v in user.items():
            user[k] = serialize_datetime(v)
            
        # exclude sensitive fields if present like hash
        if 'PASSWORD_HASH' in user:
            del user['PASSWORD_HASH']
            
        return jsonify(user), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@settings_bp.route('/profile', methods=['PUT'])
@token_required
def update_profile(current_user):
    """Update user profile fields."""
    try:
        user_id = current_user['user_id']
        data = request.json
        
        update_fields = []
        params = []
        
        allowed_fields = ['DISPLAY_NAME', 'LEGAL_NAME', 'MOBILE', 'ADDRESS', 'EMAIL']
        
        for field in allowed_fields:
            if field.lower() in data:
                update_fields.append(f"{field} = %s")
                params.append(data[field.lower()])
                
        if not update_fields:
            return jsonify({'error': 'No valid fields to update'}), 400
            
        update_fields.append("UPDATED_BY = %s")
        update_fields.append("UPDATED_ON = NOW()")
        params.append(current_user['login_id'])
        params.append(user_id)
        
        query = f"UPDATE USER_T SET {', '.join(update_fields)} WHERE USER_ID = %s"
        execute_query(query, params, commit=True)
        
        return jsonify({'message': 'Profile updated successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@settings_bp.route('/app', methods=['GET'])
@token_required
def get_app_settings(current_user):
    """Get app settings for current user (IS_SYSTEM=1 OR USER_ID=current_user)."""
    try:
        user_id = current_user['user_id']
        
        query = """
            SELECT * FROM APP_SETTING_T 
            WHERE ENABLED = 1 AND (IS_SYSTEM = 1 OR USER_ID = %s)
        """
        
        settings = execute_query(query, (user_id,))
        for s in settings:
            for k, v in s.items():
                s[k] = serialize_datetime(v)
                
        return jsonify(settings), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@settings_bp.route('/app', methods=['PUT'])
@token_required
def update_app_setting(current_user):
    """Update a user-specific setting in APP_SETTING_T."""
    try:
        user_id = current_user['user_id']
        data = request.json
        
        setting_key = data.get('setting_key')
        setting_value = data.get('setting_value')
        
        if not setting_key or setting_value is None:
            return jsonify({'error': 'setting_key and setting_value are required'}), 400
            
        # Update or insert setting
        # using REPLACE INTO or UPSERT style depending on mysql version, ON DUPLICATE KEY UPDATE is safer for MySQL
        query = """
            INSERT INTO APP_SETTING_T (
                USER_ID, SETTING_KEY, SETTING_VALUE, DATA_TYPE, 
                SETTING_GROUP, DESCRIPTION, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE 
                SETTING_VALUE = VALUES(SETTING_VALUE),
                UPDATED_BY = VALUES(CREATED_BY),
                UPDATED_ON = NOW()
        """
        params = (
            user_id, setting_key, str(setting_value), data.get('data_type', 'STRING'),
            data.get('setting_group'), data.get('description'), current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'App setting updated successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
