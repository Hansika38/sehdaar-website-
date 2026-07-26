from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

settings_bp = Blueprint('settings', __name__)

@settings_bp.route('/profile', methods=['GET'])
@token_required
def get_user_profile():
    """Get current user's profile information."""
    login_id = request.current_user.get('loginId')
    user_id = request.current_user.get('userId')
    try:
        profile = execute_query("""
            SELECT 
                u.USER_ID, 
                u.LOGIN_ID, 
                u.DISPLAY_NAME, 
                u.LEGAL_NAME, 
                u.ENTITY_TYPE, 
                u.AADHAAR_ID, 
                u.ADDRESS, 
                u.MOBILE, 
                u.EMAIL, 
                u.BANK_NAME, 
                u.BANK_BRANCH_NUMBER, 
                u.BANK_ACCOUNT_NAME, 
                u.BANK_ACCOUNT_NUMBER, 
                l.LOGIN_EMAIL, 
                r.ROLE_NAME
            FROM USER_T u
            JOIN LOGIN_T l ON u.LOGIN_ID = l.LOGIN_ID
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            WHERE l.LOGIN_ID = %s OR u.USER_ID = %s
        """, (login_id, user_id), fetchone=True)
        return jsonify({'success': True, 'profile': profile}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/profile', methods=['PUT'])
@token_required
def update_user_profile():
    """Update current user profile details."""
    login_id = request.current_user.get('loginId')
    data = request.get_json() or {}
    display_name = data.get('displayName', '').strip()
    legal_name = data.get('legalName', '').strip()
    mobile = data.get('mobile', '').strip()
    address = data.get('address', '').strip()

    try:
        execute_query("""
            UPDATE USER_T 
            SET DISPLAY_NAME = %s, LEGAL_NAME = %s, MOBILE = %s, ADDRESS = %s 
            WHERE LOGIN_ID = %s
        """, (display_name, legal_name, mobile, address, login_id))
        return jsonify({'success': True, 'message': 'Profile updated successfully.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/app', methods=['GET'])
@token_required
def get_app_settings():
    """Fetch global app configuration settings."""
    try:
        app_settings = execute_query("SELECT SETTING_KEY, SETTING_VALUE, DESCRIPTION FROM APP_SETTING_T", fetchall=True)
        return jsonify({'success': True, 'settings': app_settings}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
