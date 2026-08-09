import re
from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

staff_bp = Blueprint('staff', __name__)

# BUG FIX: contact number had no server-side validation at all — the
# frontend's <input type="tel"> looks numeric but doesn't actually restrict
# characters in a desktop browser, so letters were slipping straight into
# CONTACT_NUMBER. This mirrors the frontend's pattern (digits, +, spaces,
# hyphens, 7-15 chars) as a backend backstop.
PHONE_PATTERN = re.compile(r'^[0-9+\-\s]{7,15}$')


def _is_admin(user):
    return user.get('roleName') == 'SUPER_ADMIN'


def _user_owns_staff(staff_id, user):
    """True if the requesting user's farm owns this staff record, or they're admin."""
    if _is_admin(user):
        return True
    row = execute_query("""
        SELECT s.STAFF_ID FROM STAFF_T s JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
        WHERE s.STAFF_ID = %s AND f.USER_ID = %s
    """, (staff_id, user.get('userId')), fetchone=True)
    return bool(row)


def _user_owns_task(hk_id, user):
    """True if the requesting user's farm owns this task, or they're admin."""
    if _is_admin(user):
        return True
    row = execute_query("""
        SELECT h.HK_ID FROM HOUSEKEEPING_T h
        LEFT JOIN POND_T p ON h.POND_ID = p.POND_ID
        JOIN FARM_T f ON COALESCE(h.FARM_ID, p.FARM_ID) = f.FARM_ID
        WHERE h.HK_ID = %s AND f.USER_ID = %s
    """, (hk_id, user.get('userId')), fetchone=True)
    return bool(row)

@staff_bp.route('/', methods=['GET'])
@token_required
def get_staff():
    """List staff members scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        if is_admin:
            staff_list = execute_query("""
                SELECT 
                    s.STAFF_ID, 
                    s.FIRST_NAME, 
                    s.LAST_NAME, 
                    CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as FULL_NAME,
                    s.DESIGNATION, 
                    s.CONTACT_NUMBER as PHONE, 
                    s.EMAIL, 
                    s.JOIN_DATE as JOINING_DATE, 
                    s.ENABLED, 
                    COALESCE(s.STAFF_TYPE, 'WORKER') as STAFF_TYPE,
                    s.FARM_ID,
                    f.FARM_NAME
                FROM STAFF_T s
                LEFT JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
                ORDER BY s.STAFF_ID DESC
            """, fetchall=True)
        else:
            staff_list = execute_query("""
                SELECT 
                    s.STAFF_ID, 
                    s.FIRST_NAME, 
                    s.LAST_NAME, 
                    CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as FULL_NAME,
                    s.DESIGNATION, 
                    s.CONTACT_NUMBER as PHONE, 
                    s.EMAIL, 
                    s.JOIN_DATE as JOINING_DATE, 
                    s.ENABLED, 
                    COALESCE(s.STAFF_TYPE, 'WORKER') as STAFF_TYPE,
                    s.FARM_ID,
                    f.FARM_NAME
                FROM STAFF_T s
                JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY s.STAFF_ID DESC
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'staff': staff_list or []}), 200
    except Exception as e:
        print(f"Error fetching staff: {e}")
        return jsonify({'success': False, 'message': str(e), 'staff': []}), 200

@staff_bp.route('/', methods=['POST'])
@token_required
def create_staff():
    """Add a new staff member."""
    data = request.get_json() or {}
    first_name = data.get('firstName', '').strip()
    last_name = data.get('lastName', '').strip()
    designation = data.get('designation', '').strip()
    phone = data.get('phone', '').strip()
    email = data.get('email', '').strip()
    farm_id = data.get('farmId')
    staff_type = data.get('staffType', 'WORKER').strip()  # WORKER, SUPERVISOR, or MANAGER

    if not first_name:
        return jsonify({'success': False, 'message': 'First name is required.'}), 400

    if phone and not PHONE_PATTERN.match(phone):
        return jsonify({'success': False, 'message': 'Contact number must be 7-15 digits (may include +, spaces, hyphens) — no letters.'}), 400

    user = request.current_user
    is_admin = _is_admin(user)

    try:
        if farm_id:
            # SECURITY FIX (IDOR): previously any farmId could be passed
            # with no check that the caller actually owns it — a user could
            # attach staff to a farm they don't control. Now verified unless admin.
            if not is_admin:
                owned = execute_query("SELECT FARM_ID FROM FARM_T WHERE FARM_ID = %s AND USER_ID = %s", (farm_id, user.get('userId')), fetchone=True)
                if not owned:
                    return jsonify({'success': False, 'message': 'Selected farm does not exist or you do not have permission to add staff to it.'}), 403
        else:
            user_id = user.get('userId')
            user_farms = execute_query("SELECT FARM_ID FROM FARM_T WHERE USER_ID = %s LIMIT 1", (user_id,), fetchone=True)
            if user_farms:
                farm_id = user_farms['FARM_ID']
            else:
                # SECURITY/BUG FIX: this used to silently default to
                # farm_id = 1 (which may belong to a different user
                # entirely) if the caller had no farms of their own.
                # Now returns a clear error instead of a silent misassignment.
                return jsonify({'success': False, 'message': 'You have no farm yet — create a farm before adding staff.'}), 400

        staff_id = execute_query("""
            INSERT INTO STAFF_T (FIRST_NAME, LAST_NAME, DESIGNATION, CONTACT_NUMBER, EMAIL, FARM_ID, STAFF_TYPE, JOIN_DATE, ENABLED)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), 1)
        """, (first_name, last_name, designation, phone, email, farm_id, staff_type))
        return jsonify({'success': True, 'message': 'Staff member added.', 'staffId': staff_id}), 201
    except Exception as e:
        print(f"Error creating staff: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['PUT'])
@token_required
def update_staff(staff_id):
    """Update staff member info."""
    # SECURITY FIX (IDOR): this had no ownership check at all — any logged-in
    # user could edit any staff member on any farm by ID. get_staff() above
    # already scopes reads by ownership; writes are now scoped the same way.
    if not _user_owns_staff(staff_id, request.current_user):
        return jsonify({'success': False, 'message': 'Staff member not found or you do not have permission to edit them.'}), 404

    data = request.get_json() or {}
    first_name = data.get('firstName', '').strip()
    last_name = data.get('lastName', '').strip()
    designation = data.get('designation', '').strip()
    phone = data.get('phone', '').strip()
    email = data.get('email', '').strip()
    farm_id = data.get('farmId')
    staff_type = data.get('staffType', 'WORKER').strip()

    if phone and not PHONE_PATTERN.match(phone):
        return jsonify({'success': False, 'message': 'Contact number must be 7-15 digits (may include +, spaces, hyphens) — no letters.'}), 400

    try:
        execute_query("""
            UPDATE STAFF_T 
            SET FIRST_NAME = %s, LAST_NAME = %s, DESIGNATION = %s, CONTACT_NUMBER = %s, EMAIL = %s,
                STAFF_TYPE = %s, FARM_ID = COALESCE(%s, FARM_ID)
            WHERE STAFF_ID = %s
        """, (first_name, last_name, designation, phone, email, staff_type, farm_id, staff_id))
        return jsonify({'success': True, 'message': 'Staff member updated.'}), 200
    except Exception as e:
        print(f"Error updating staff: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['DELETE'])
@token_required
def delete_staff(staff_id):
    """Delete a staff member."""
    # SECURITY FIX (IDOR): same issue as update_staff above.
    if not _user_owns_staff(staff_id, request.current_user):
        return jsonify({'success': False, 'message': 'Staff member not found or you do not have permission to delete them.'}), 404
    try:
        execute_query("DELETE FROM STAFF_T WHERE STAFF_ID = %s", (staff_id,))
        return jsonify({'success': True, 'message': 'Staff member deleted.'}), 200
    except Exception as e:
        print(f"Error deleting staff: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks', methods=['GET'])
@token_required
def get_tasks():
    """List operational job tasks scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        if is_admin:
            tasks = execute_query("""
                SELECT 
                    h.HK_ID as JOB_ID, 
                    COALESCE(h.TASK_TYPE, 'Field Task') as JOB_TITLE, 
                    COALESCE(h.TASK_DETAIL, '') as DESCRIPTION, 
                    CASE 
                        WHEN h.VERIFIED_BY IS NOT NULL THEN 'VERIFIED'
                        WHEN h.COMPLETED = 1 THEN 'COMPLETED' 
                        ELSE 'PENDING' 
                    END as STATUS, 
                    'MEDIUM' as PRIORITY, 
                    h.DUE_DATE, 
                    CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as ASSIGNED_TO,
                    p.POND_NAME,
                    f.FARM_NAME
                FROM HOUSEKEEPING_T h
                LEFT JOIN STAFF_T s ON h.ASSIGNED_TO = s.STAFF_ID
                LEFT JOIN POND_T p ON h.POND_ID = p.POND_ID
                LEFT JOIN FARM_T f ON COALESCE(h.FARM_ID, p.FARM_ID) = f.FARM_ID
                ORDER BY h.HK_ID DESC
            """, fetchall=True)
        else:
            tasks = execute_query("""
                SELECT 
                    h.HK_ID as JOB_ID, 
                    COALESCE(h.TASK_TYPE, 'Field Task') as JOB_TITLE, 
                    COALESCE(h.TASK_DETAIL, '') as DESCRIPTION, 
                    CASE 
                        WHEN h.VERIFIED_BY IS NOT NULL THEN 'VERIFIED'
                        WHEN h.COMPLETED = 1 THEN 'COMPLETED' 
                        ELSE 'PENDING' 
                    END as STATUS, 
                    'MEDIUM' as PRIORITY, 
                    h.DUE_DATE, 
                    CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as ASSIGNED_TO,
                    p.POND_NAME,
                    f.FARM_NAME
                FROM HOUSEKEEPING_T h
                LEFT JOIN STAFF_T s ON h.ASSIGNED_TO = s.STAFF_ID
                LEFT JOIN POND_T p ON h.POND_ID = p.POND_ID
                JOIN FARM_T f ON COALESCE(h.FARM_ID, p.FARM_ID) = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY h.HK_ID DESC
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'tasks': tasks or []}), 200
    except Exception as e:
        print(f"Error fetching tasks: {e}")
        return jsonify({'success': False, 'message': str(e), 'tasks': []}), 200

@staff_bp.route('/tasks', methods=['POST'])
@token_required
def create_task():
    """Create a new job task."""
    data = request.get_json() or {}
    job_title = data.get('jobTitle', '').strip()
    description = data.get('description', '').strip()
    staff_id = data.get('staffId')
    pond_id = data.get('pondId')
    due_date = data.get('dueDate')

    if not job_title:
        return jsonify({'success': False, 'message': 'Job title is required.'}), 400

    try:
        user_id = request.current_user.get('userId')
        user = request.current_user
        is_admin = _is_admin(user)
        farm_id = None
        if pond_id:
            pond_res = execute_query("SELECT FARM_ID FROM POND_T WHERE POND_ID = %s", (pond_id,), fetchone=True)
            if pond_res:
                farm_id = pond_res['FARM_ID']

        if not farm_id:
            user_farms = execute_query("SELECT FARM_ID FROM FARM_T WHERE USER_ID = %s LIMIT 1", (user_id,), fetchone=True)
            if user_farms:
                farm_id = user_farms['FARM_ID']
            else:
                # SECURITY/BUG FIX: same silent farm_id=1 fallback issue as
                # create_staff — removed in favor of a clear error.
                return jsonify({'success': False, 'message': 'You have no farm yet — create a farm before assigning tasks.'}), 400

        # SECURITY FIX (IDOR): verify the resolved farm actually belongs to
        # the caller (covers the pond_id path above, where farm_id comes
        # from someone else's pond if they guess a pond ID that isn't theirs).
        if not is_admin:
            owned = execute_query("SELECT FARM_ID FROM FARM_T WHERE FARM_ID = %s AND USER_ID = %s", (farm_id, user_id), fetchone=True)
            if not owned:
                return jsonify({'success': False, 'message': 'You do not have permission to create tasks for this farm/pond.'}), 403

        # Check if logged in user has a corresponding STAFF_ID in STAFF_T
        assigned_by_staff_id = None
        staff_by_user = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE FARM_ID = %s LIMIT 1", (farm_id,), fetchone=True)
        if staff_by_user:
            assigned_by_staff_id = staff_by_user['STAFF_ID']

        task_id = execute_query("""
            INSERT INTO HOUSEKEEPING_T (FARM_ID, POND_ID, TASK_TYPE, TASK_DETAIL, ASSIGNED_TO, ASSIGNED_BY, ASSIGNED_DATE, DUE_DATE, COMPLETED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, CURDATE(), %s, 0, NOW())
        """, (farm_id, pond_id or None, job_title, description, staff_id or None, assigned_by_staff_id, due_date or None))
        return jsonify({'success': True, 'message': 'Task created successfully.', 'jobId': task_id}), 201
    except Exception as e:
        print(f"Error creating task: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks/<int:job_id>/status', methods=['PUT'])
@token_required
def update_task_status(job_id):
    """Update job task status."""
    # SECURITY FIX (IDOR): any logged-in user could mark/verify any other
    # farm's tasks complete by guessing the ID. Scoped to ownership now.
    if not _user_owns_task(job_id, request.current_user):
        return jsonify({'success': False, 'message': 'Task not found or you do not have permission to update it.'}), 404

    data = request.get_json() or {}
    status = data.get('status', 'PENDING').upper()
    user_id = request.current_user.get('userId')

    try:
        # Check if logged in user has a corresponding STAFF_ID in STAFF_T via LOGIN_ID
        staff_id_val = None
        st = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE LOGIN_ID = %s LIMIT 1", (user_id,), fetchone=True)
        if st:
            staff_id_val = st['STAFF_ID']
        else:
            task_hk = execute_query("SELECT ASSIGNED_TO FROM HOUSEKEEPING_T WHERE HK_ID = %s", (job_id,), fetchone=True)
            if task_hk and task_hk.get('ASSIGNED_TO'):
                staff_id_val = task_hk['ASSIGNED_TO']
            else:
                first_staff = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE ENABLED = 1 LIMIT 1", fetchone=True)
                staff_id_val = first_staff['STAFF_ID'] if first_staff else None

        if status in ['COMPLETED']:
            execute_query("""
                UPDATE HOUSEKEEPING_T 
                SET COMPLETED = 1, COMPLETED_BY = %s, COMPLETED_ON = NOW() 
                WHERE HK_ID = %s
            """, (staff_id_val, job_id))
        elif status in ['VERIFIED']:
            execute_query("""
                UPDATE HOUSEKEEPING_T 
                SET COMPLETED = 1, VERIFIED_BY = %s, VERIFIED_ON = NOW() 
                WHERE HK_ID = %s
            """, (staff_id_val, job_id))
        else:
            execute_query("""
                UPDATE HOUSEKEEPING_T 
                SET COMPLETED = 0, COMPLETED_BY = NULL, COMPLETED_ON = NULL, VERIFIED_BY = NULL, VERIFIED_ON = NULL 
                WHERE HK_ID = %s
            """, (job_id,))

        return jsonify({'success': True, 'message': 'Task status updated.'}), 200
    except Exception as e:
        print(f"Error updating task status: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks/<int:job_id>', methods=['PUT'])
@token_required
def update_task(job_id):
    """Update job task details."""
    # SECURITY FIX (IDOR): same as update_task_status.
    if not _user_owns_task(job_id, request.current_user):
        return jsonify({'success': False, 'message': 'Task not found or you do not have permission to edit it.'}), 404

    data = request.get_json() or {}
    job_title = data.get('jobTitle', '').strip()
    description = data.get('description', '').strip()
    staff_id = data.get('staffId')
    pond_id = data.get('pondId')
    due_date = data.get('dueDate')
    status = (data.get('status') or 'PENDING').upper()
    user_id = request.current_user.get('userId')

    try:
        staff_id_val = None
        st = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE LOGIN_ID = %s LIMIT 1", (user_id,), fetchone=True)
        if st:
            staff_id_val = st['STAFF_ID']
        else:
            staff_id_val = staff_id or None
            if not staff_id_val:
                first_staff = execute_query("SELECT STAFF_ID FROM STAFF_T WHERE ENABLED = 1 LIMIT 1", fetchone=True)
                staff_id_val = first_staff['STAFF_ID'] if first_staff else None

        completed_val = 1 if status in ['COMPLETED', 'VERIFIED'] else 0

        execute_query("""
            UPDATE HOUSEKEEPING_T 
            SET TASK_TYPE = COALESCE(NULLIF(%s, ''), TASK_TYPE),
                TASK_DETAIL = %s,
                ASSIGNED_TO = COALESCE(%s, ASSIGNED_TO),
                POND_ID = COALESCE(%s, POND_ID),
                DUE_DATE = COALESCE(%s, DUE_DATE),
                COMPLETED = %s,
                COMPLETED_BY = IF(%s = 1, COALESCE(%s, COMPLETED_BY), NULL),
                COMPLETED_ON = IF(%s = 1, NOW(), NULL)
            WHERE HK_ID = %s
        """, (job_title, description, staff_id or None, pond_id or None, due_date or None, completed_val, completed_val, staff_id_val, completed_val, job_id))

        return jsonify({'success': True, 'message': 'Task updated successfully.'}), 200
    except Exception as e:
        print(f"Error updating task: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks/<int:job_id>', methods=['DELETE'])
@token_required
def delete_task(job_id):
    """Delete a task."""
    # SECURITY FIX (IDOR): same as update_task_status.
    if not _user_owns_task(job_id, request.current_user):
        return jsonify({'success': False, 'message': 'Task not found or you do not have permission to delete it.'}), 404
    try:
        execute_query("DELETE FROM HOUSEKEEPING_T WHERE HK_ID = %s", (job_id,))
        return jsonify({'success': True, 'message': 'Task deleted.'}), 200
    except Exception as e:
        print(f"Error deleting task: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
