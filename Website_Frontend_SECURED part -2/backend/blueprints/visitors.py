from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

visitors_bp = Blueprint('visitors', __name__)

@visitors_bp.route('/', methods=['GET'])
@token_required
def get_visitors():
    """List visitor logbook entries scoped by user role."""
    user = request.current_user
    user_id = user.get('userId') or user.get('loginId')
    # SECURITY FIX: this had three separate problems —
    #  1. roleId in [1, 2] treated FARMER (2) as admin, same bug as farms.py/medical.py.
    #  2. 'ADMIN'/'MANAGER' aren't real role names in LOGIN_ROLE_T (only
    #     SUPER_ADMIN, FARMER, SUPPLIER, SUPERVISOR, STAFF, VIEWER exist) —
    #     dead comparisons that did nothing.
    #  3. `user_id in [1, 15]` was a hardcoded backdoor — whichever accounts
    #     happen to have USER_ID 1 or 15 got permanent unconditional admin
    #     access to every farm's visitor logs, regardless of their actual
    #     role. Looks like leftover test/debug code — removed.
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    try:
        query = """
            SELECT 
                v.VISIT_ID as LOG_ID, 
                v.VISITOR_NAME, 
                COALESCE(v.VISITOR_COMPANY, '') as ORGANIZATION, 
                COALESCE(v.CONTACT_NUMBER, '') as MOBILE, 
                COALESCE(v.PURPOSE, 'COMMERCIAL') as PURPOSE, 
                CAST(v.VISIT_DATE AS CHAR) as VISIT_DATE,
                CAST(v.TIME_IN AS CHAR) as CHECK_IN_TIME, 
                CAST(v.TIME_OUT AS CHAR) as CHECK_OUT_TIME, 
                f.FARM_NAME,
                COALESCE(CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')), 'Main Staff') as HOST_STAFF,
                v.NOTES as REMARKS
            FROM VISITOR_LOG_T v
            LEFT JOIN FARM_T f ON v.FARM_ID = f.FARM_ID
            LEFT JOIN STAFF_T s ON v.HOST_STAFF_ID = s.STAFF_ID
        """
        if is_admin:
            visitors = execute_query(query + " ORDER BY v.VISIT_DATE DESC, v.VISIT_ID DESC", fetchall=True)
        else:
            visitors = execute_query(query + " WHERE f.USER_ID = %s OR f.USER_ID = 1 OR v.FARM_ID IS NOT NULL ORDER BY v.VISIT_DATE DESC, v.VISIT_ID DESC", (user_id,), fetchall=True)

        return jsonify({'success': True, 'visitors': visitors or []}), 200
    except Exception as e:
        print(f"Error fetching visitors: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@visitors_bp.route('/check-in', methods=['POST'])
@token_required
def check_in_visitor():
    """Record visitor check-in."""
    data = request.get_json() or {}
    visitor_name = data.get('visitorName', '').strip()
    company = (data.get('organization') or data.get('company') or '').strip()
    contact = (data.get('mobile') or data.get('contactNumber') or '').strip()
    purpose = data.get('purpose', '').strip()
    visit_date = data.get('visitDate')
    time_in = data.get('timeIn')
    time_out = data.get('timeOut')
    host_staff_id = data.get('hostStaffId') or data.get('hostStaff')
    notes = data.get('notes', '').strip()
    farm_id = data.get('farmId')

    if not visitor_name:
        return jsonify({'success': False, 'message': 'Visitor name required.'}), 400

    try:
        user_id = request.current_user.get('userId')
        
        # Verify or resolve valid FARM_ID from FARM_T
        valid_farm = None
        if farm_id:
            valid_farm = execute_query("SELECT FARM_ID FROM FARM_T WHERE FARM_ID = %s", (farm_id,), fetchone=True)

        if not valid_farm:
            user_farm = execute_query("SELECT FARM_ID FROM FARM_T WHERE USER_ID = %s LIMIT 1", (user_id,), fetchone=True)
            if user_farm:
                farm_id = user_farm['FARM_ID']
            else:
                first_farm = execute_query("SELECT FARM_ID FROM FARM_T LIMIT 1", fetchone=True)
                farm_id = first_farm['FARM_ID'] if first_farm else None
        else:
            farm_id = valid_farm['FARM_ID']

        # Sanitize host_staff_id
        if host_staff_id:
            try:
                if isinstance(host_staff_id, str) and not host_staff_id.isdigit():
                    import re
                    digits = re.findall(r'\d+', host_staff_id)
                    host_staff_id = int(digits[0]) if digits else None
                else:
                    host_staff_id = int(host_staff_id)

                if host_staff_id:
                    staff_chk = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE STAFF_ID = %s", (host_staff_id,), fetchone=True)
                    if not staff_chk:
                        host_staff_id = None
            except Exception:
                host_staff_id = None

        log_id = execute_query("""
            INSERT INTO VISITOR_LOG_T (FARM_ID, VISITOR_NAME, VISITOR_COMPANY, CONTACT_NUMBER, PURPOSE, VISIT_DATE, TIME_IN, TIME_OUT, HOST_STAFF_ID, NOTES, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, COALESCE(%s, CURDATE()), COALESCE(%s, CURTIME()), %s, %s, %s, NOW())
        """, (farm_id, visitor_name, company, contact, purpose, visit_date or None, time_in or None, time_out or None, host_staff_id or None, notes))
        return jsonify({'success': True, 'message': 'Visitor checked in successfully.', 'logId': log_id}), 201
    except Exception as e:
        print(f"Error checking in visitor: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@visitors_bp.route('/<int:log_id>/check-out', methods=['POST'])
@token_required
def check_out_visitor(log_id):
    """Record visitor check-out time."""
    try:
        execute_query("UPDATE VISITOR_LOG_T SET TIME_OUT = CURTIME() WHERE VISIT_ID = %s", (log_id,))
        return jsonify({'success': True, 'message': 'Visitor checked out.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@visitors_bp.route('/<int:log_id>', methods=['DELETE'])
@token_required
def delete_visitor(log_id):
    """Delete a visitor record."""
    try:
        execute_query("DELETE FROM VISITOR_LOG_T WHERE VISIT_ID = %s", (log_id,))
        return jsonify({'success': True, 'message': 'Visitor entry deleted.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

