from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required, role_required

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
                l.LOGIN_EMAIL, 
                r.ROLE_NAME
            FROM LOGIN_T l
            LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            WHERE l.LOGIN_ID = %s OR u.USER_ID = %s
        """, (login_id, user_id), fetchone=True)

        if not profile:
            profile = {
                'LOGIN_ID': login_id,
                'USER_ID': user_id,
                'LOGIN_EMAIL': request.current_user.get('email'),
                'DISPLAY_NAME': request.current_user.get('displayName', 'User'),
                'ROLE_NAME': request.current_user.get('roleName', 'FARMER'),
                'MOBILE': request.current_user.get('mobile', '')
            }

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
    entity_type = data.get('entityType', 'INDIVIDUAL').strip()
    address = data.get('address', '').strip()

    try:
        execute_query("""
            UPDATE USER_T 
            SET DISPLAY_NAME = %s, LEGAL_NAME = %s, MOBILE = %s, ENTITY_TYPE = %s, ADDRESS = %s 
            WHERE LOGIN_ID = %s
        """, (display_name, legal_name, mobile, entity_type, address, login_id))
        return jsonify({'success': True, 'message': 'Profile updated successfully.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/app', methods=['GET'])
@token_required
def get_app_settings():
    """Fetch global app configuration settings."""
    try:
        app_settings = execute_query("SELECT SETTING_KEY, SETTING_VALUE, DESCRIPTION FROM APP_SETTING_T", fetchall=True)
        return jsonify({'success': True, 'settings': app_settings or []}), 200
    except Exception as e:
        return jsonify({'success': True, 'settings': []}), 200

@settings_bp.route('/company', methods=['GET'])
@token_required
@role_required('SUPER_ADMIN')
def get_company_portfolio():
    """Fetch global company portfolio metrics for Super Admin oversight."""
    try:
        f_res = execute_query("SELECT COUNT(*) as cnt FROM FARM_T", fetchone=True)
        total_farms = f_res.get('cnt', 0) if f_res else 0

        p_res = execute_query("SELECT COUNT(*) as cnt FROM POND_T", fetchone=True)
        total_ponds = p_res.get('cnt', 0) if p_res else 0

        u_res = execute_query("SELECT COUNT(*) as cnt FROM STAFF_T WHERE ENABLED = 1", fetchone=True)
        total_farmers = u_res.get('cnt', 0) if u_res else 0

        try:
            sens_res = execute_query("SELECT COUNT(*) as cnt FROM SENSOR_REF_T WHERE ENABLED = 1", fetchone=True)
            active_sensors = sens_res.get('cnt', 0) if sens_res else 0
        except Exception:
            active_sensors = 0

        try:
            dev_res = execute_query("SELECT COUNT(*) as cnt FROM DEVICE_T WHERE ENABLED = 1", fetchone=True)
            active_devices = dev_res.get('cnt', 0) if dev_res else 0
        except Exception:
            active_devices = 0

        try:
            # SECURITY FIX / BUG FIX (Round 2): SENSOR_ALERT_T has no STATUS
            # column (it's a threshold-definition table — MIN_VALUE/MAX_VALUE/
            # SEVERITY). Actual breach events with an acknowledgement state
            # live in SENSOR_INCIDENT_T.ACKNOWLEDGED, so this always threw and
            # silently fell back to 0 via the except below.
            a_res = execute_query("SELECT COUNT(*) as cnt FROM SENSOR_INCIDENT_T WHERE ACKNOWLEDGED = 0", fetchone=True)
            unresolved_alerts = a_res.get('cnt', 0) if a_res else 0
        except Exception:
            unresolved_alerts = 0

        return jsonify({
            'success': True,
            'companyMetrics': {
                'monitoredFarms': total_farms,
                'totalPonds': total_ponds,
                'registeredFarmers': total_farmers,
                'activeSensors': active_sensors,
                'activeDevices': active_devices,
                'unresolvedAlerts': unresolved_alerts
            }
        }), 200
    except Exception as e:
        print(f"Error fetching company portfolio: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

# ─── SUPER ADMIN USER & ROLE MANAGEMENT ENDPOINTS ───

@settings_bp.route('/admin/users', methods=['GET'])
@token_required
@role_required('SUPER_ADMIN')
def get_all_users_admin():
    """List all platform users for Super Admin oversight."""
    try:
        users = execute_query("""
            SELECT 
                l.LOGIN_ID,
                l.LOGIN_EMAIL,
                l.ROLE_ID,
                r.ROLE_NAME,
                l.ENABLED,
                l.LOGIN_ATTEMPTS,
                l.LAST_LOGIN,
                u.USER_ID,
                u.DISPLAY_NAME,
                u.LEGAL_NAME,
                u.MOBILE,
                u.ENTITY_TYPE,
                (SELECT COUNT(*) FROM FARM_T f WHERE f.USER_ID = u.USER_ID) as FARM_COUNT
            FROM LOGIN_T l
            LEFT JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
            LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID
            ORDER BY l.LOGIN_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'users': users}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/admin/users/<int:target_login_id>/role', methods=['PUT'])
@token_required
@role_required('SUPER_ADMIN')
def update_user_role_admin(target_login_id):
    """Update role, entity type, and status of a user (Super Admin authority)."""
    data = request.get_json() or {}
    role_id = data.get('roleId')
    entity_type = data.get('entityType')
    enabled = 1 if data.get('enabled', True) else 0

    if not role_id:
        return jsonify({'success': False, 'message': 'Role ID is required.'}), 400

    try:
        # SECURITY FIX (Round 2): roleId used to be applied straight to
        # LOGIN_T with no validation — a malformed or out-of-range value
        # (or one crafted to match a role never meant to be assignable this
        # way) would be written as-is. Now checked against the real role
        # catalogue before it's applied.
        valid_role = execute_query("SELECT ROLE_ID FROM LOGIN_ROLE_T WHERE ROLE_ID = %s", (role_id,), fetchone=True)
        if not valid_role:
            return jsonify({'success': False, 'message': 'Invalid role ID.'}), 400

        execute_query("UPDATE LOGIN_T SET ROLE_ID = %s, ENABLED = %s WHERE LOGIN_ID = %s", (role_id, enabled, target_login_id))
        if entity_type:
            execute_query("UPDATE USER_T SET ENTITY_TYPE = %s WHERE LOGIN_ID = %s", (entity_type, target_login_id))
        return jsonify({'success': True, 'message': 'User role and permissions updated successfully.'}), 200
    except Exception as e:
        print(f"Error updating user role: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/admin/users/<int:target_login_id>/toggle-status', methods=['POST'])
@token_required
@role_required('SUPER_ADMIN')
def toggle_user_status_admin(target_login_id):
    """Toggle user account enabled/disabled status."""
    try:
        user = execute_query("SELECT ENABLED FROM LOGIN_T WHERE LOGIN_ID = %s", (target_login_id,), fetchone=True)
        if not user:
            return jsonify({'success': False, 'message': 'User not found.'}), 404

        new_status = 0 if user.get('ENABLED') == 1 else 1
        execute_query("UPDATE LOGIN_T SET ENABLED = %s WHERE LOGIN_ID = %s", (new_status, target_login_id))
        return jsonify({'success': True, 'message': f'User account {"enabled" if new_status == 1 else "disabled"}.', 'enabled': new_status}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@settings_bp.route('/admin/roles', methods=['GET'])
@token_required
@role_required('SUPER_ADMIN')
def get_roles_admin():
    """List available system roles."""
    try:
        roles = execute_query("SELECT ROLE_ID, ROLE_NAME, DESCRIPTION FROM LOGIN_ROLE_T", fetchall=True)
        return jsonify({'success': True, 'roles': roles}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
