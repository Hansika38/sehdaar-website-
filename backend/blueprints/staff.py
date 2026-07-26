from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

staff_bp = Blueprint('staff', __name__)

@staff_bp.route('/', methods=['GET'])
@token_required
def get_staff():
    """List staff members."""
    try:
        staff_list = execute_query("""
            SELECT 
                s.STAFF_ID, 
                s.FIRST_NAME, 
                s.LAST_NAME, 
                CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as FULL_NAME,
                s.DESIGNATION, 
                s.PHONE, 
                s.EMAIL, 
                s.JOINING_DATE, 
                s.ENABLED, 
                f.FARM_NAME
            FROM STAFF_T s
            LEFT JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
            ORDER BY s.STAFF_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'staff': staff_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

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

    if not first_name:
        return jsonify({'success': False, 'message': 'First name is required.'}), 400

    try:
        staff_id = execute_query("""
            INSERT INTO STAFF_T (FIRST_NAME, LAST_NAME, DESIGNATION, PHONE, EMAIL, FARM_ID, JOINING_DATE, ENABLED)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), 1)
        """, (first_name, last_name, designation, phone, email, farm_id))
        return jsonify({'success': True, 'message': 'Staff member added.', 'staffId': staff_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['PUT'])
@token_required
def update_staff(staff_id):
    """Update staff member info."""
    data = request.get_json() or {}
    first_name = data.get('firstName', '').strip()
    last_name = data.get('lastName', '').strip()
    designation = data.get('designation', '').strip()

    try:
        execute_query("""
            UPDATE STAFF_T 
            SET FIRST_NAME = %s, LAST_NAME = %s, DESIGNATION = %s 
            WHERE STAFF_ID = %s
        """, (first_name, last_name, designation, staff_id))
        return jsonify({'success': True, 'message': 'Staff member updated.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['DELETE'])
@token_required
def delete_staff(staff_id):
    """Delete a staff member."""
    try:
        execute_query("DELETE FROM STAFF_T WHERE STAFF_ID = %s", (staff_id,))
        return jsonify({'success': True, 'message': 'Staff member deleted.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks', methods=['GET'])
@token_required
def get_tasks():
    """List operational job tasks."""
    try:
        tasks = execute_query("""
            SELECT 
                j.JOB_ID, 
                j.JOB_TITLE, 
                j.DESCRIPTION, 
                j.STATUS, 
                j.PRIORITY, 
                j.DUE_DATE, 
                CONCAT(s.FIRST_NAME, ' ', COALESCE(s.LAST_NAME, '')) as ASSIGNED_TO,
                p.POND_NAME,
                f.FARM_NAME
            FROM JOB_T j
            LEFT JOIN STAFF_T s ON j.STAFF_ID = s.STAFF_ID
            LEFT JOIN POND_T p ON j.POND_ID = p.POND_ID
            LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            ORDER BY j.JOB_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'tasks': tasks}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks', methods=['POST'])
@token_required
def create_task():
    """Create a new job task."""
    data = request.get_json() or {}
    job_title = data.get('jobTitle', '').strip()
    description = data.get('description', '').strip()
    staff_id = data.get('staffId')
    pond_id = data.get('pondId')

    if not job_title:
        return jsonify({'success': False, 'message': 'Job title is required.'}), 400

    try:
        job_id = execute_query("""
            INSERT INTO JOB_T (JOB_TITLE, DESCRIPTION, STAFF_ID, POND_ID, STATUS, PRIORITY, CREATED_ON)
            VALUES (%s, %s, %s, %s, 'PENDING', 'MEDIUM', NOW())
        """, (job_title, description, staff_id, pond_id))
        return jsonify({'success': True, 'message': 'Task created.', 'jobId': job_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks/<int:job_id>/status', methods=['PUT'])
@token_required
def update_task_status(job_id):
    """Update status of a job task."""
    data = request.get_json() or {}
    status = data.get('status', 'COMPLETED')
    try:
        execute_query("UPDATE JOB_T SET STATUS = %s, UPDATED_ON = NOW() WHERE JOB_ID = %s", (status, job_id))
        return jsonify({'success': True, 'message': 'Task status updated.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@staff_bp.route('/tasks/<int:job_id>', methods=['DELETE'])
@token_required
def delete_task(job_id):
    """Delete a task."""
    try:
        execute_query("DELETE FROM JOB_T WHERE JOB_ID = %s", (job_id,))
        return jsonify({'success': True, 'message': 'Task deleted.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
