from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, build_farm_filter
from datetime import date, datetime

staff_bp = Blueprint('staff', __name__)

def serialize_datetime(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return obj

@staff_bp.route('/', methods=['GET'])
@token_required
def get_staff(current_user):
    """List staff from STAFF_T joined with FARM_T."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='s')
        
        query = f"""
            SELECT s.STAFF_ID, s.FARM_ID, s.LOGIN_ID, s.FIRST_NAME, s.LAST_NAME, 
                   s.STAFF_TYPE, s.DESIGNATION, s.SUPERVISOR_ID, s.CONTACT_NUMBER, 
                   s.EMAIL, s.ADDRESS, s.JOIN_DATE, s.AADHAAR_ID, s.BANK_NAME, 
                   s.BANK_BRANCH_NUMBER, s.BANK_ACCOUNT_NAME, s.BANK_ACCOUNT_NUMBER, 
                   s.BANK_SWIFT_CODE, s.NOTES, s.ENABLED, s.CREATED_ON, s.CREATED_BY, 
                   s.UPDATED_ON, s.UPDATED_BY, f.FARM_NAME
            FROM STAFF_T s
            JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
            WHERE s.ENABLED = 1 {farm_filter}
        """
        
        staff = execute_query(query, params)
        for s in staff:
            for k, v in s.items():
                s[k] = serialize_datetime(v)
                
        return jsonify(staff), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/', methods=['POST'])
@token_required
@role_required('FARMER', 'ADMIN', 'SUPER_ADMIN')
def create_staff(current_user):
    """Create staff member."""
    try:
        data = request.json
        farm_id = data.get('farm_id')
        first_name = data.get('first_name')
        contact_number = data.get('contact_number')
        
        if not farm_id or not first_name or not contact_number:
            return jsonify({'error': 'farm_id, first_name and contact_number are required'}), 400
            
        query = """
            INSERT INTO STAFF_T (
                FARM_ID, FIRST_NAME, LAST_NAME, STAFF_TYPE, DESIGNATION, 
                SUPERVISOR_ID, CONTACT_NUMBER, EMAIL, ADDRESS, JOIN_DATE, 
                AADHAAR_ID, BANK_NAME, BANK_BRANCH_NUMBER, BANK_ACCOUNT_NAME, 
                BANK_ACCOUNT_NUMBER, BANK_SWIFT_CODE, NOTES, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            farm_id, first_name, data.get('last_name'), data.get('staff_type', 'WORKER'),
            data.get('designation'), data.get('supervisor_id'), contact_number,
            data.get('email'), data.get('address'), data.get('join_date'),
            data.get('aadhaar_id'), data.get('bank_name'), data.get('bank_branch_number'),
            data.get('bank_account_name'), data.get('bank_account_number'),
            data.get('bank_swift_code'), data.get('notes'), current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Staff created successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['PUT'])
@token_required
def update_staff(current_user, staff_id):
    """Update staff."""
    try:
        data = request.json
        
        # Build dynamic update query
        update_fields = []
        params = []
        for key, value in data.items():
            if key not in ['staff_id', 'created_on', 'created_by', 'updated_on', 'updated_by'] and hasattr(value, '__class__'):
                update_fields.append(f"{key.upper()} = %s")
                params.append(value)
                
        if not update_fields:
            return jsonify({'error': 'No fields to update'}), 400
            
        update_fields.append("UPDATED_BY = %s")
        update_fields.append("UPDATED_ON = NOW()")
        params.append(current_user['login_id'])
        params.append(staff_id)
        
        query = f"UPDATE STAFF_T SET {', '.join(update_fields)} WHERE STAFF_ID = %s"
        execute_query(query, params, commit=True)
        
        return jsonify({'message': 'Staff updated successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/<int:staff_id>', methods=['DELETE'])
@token_required
@role_required('ADMIN', 'SUPER_ADMIN')
def delete_staff(current_user, staff_id):
    """Soft-delete staff member."""
    try:
        query = "UPDATE STAFF_T SET ENABLED = 0, UPDATED_BY = %s, UPDATED_ON = NOW() WHERE STAFF_ID = %s"
        execute_query(query, (current_user['login_id'], staff_id), commit=True)
        return jsonify({'message': 'Staff deleted successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/jobs', methods=['GET'])
@token_required
def get_jobs(current_user):
    """List job templates from JOB_T."""
    try:
        query = "SELECT * FROM JOB_T WHERE ENABLED = 1"
        jobs = execute_query(query)
        for j in jobs:
            for k, v in j.items():
                j[k] = serialize_datetime(v)
        return jsonify(jobs), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/tasks', methods=['GET'])
@token_required
def get_tasks(current_user):
    """List task assignments."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='h')
        
        query = f"""
            SELECT h.*, j.JOB_NAME, s.FIRST_NAME as ASSIGNED_TO_NAME, 
                   p.POND_NAME, f.FARM_NAME
            FROM HOUSEKEEPING_T h
            LEFT JOIN JOB_T j ON h.JOB_ID = j.JOB_ID
            LEFT JOIN STAFF_T s ON h.ASSIGNED_TO = s.STAFF_ID
            LEFT JOIN POND_T p ON h.POND_ID = p.POND_ID
            JOIN FARM_T f ON h.FARM_ID = f.FARM_ID
            WHERE 1=1 {farm_filter}
        """
        tasks = execute_query(query, params)
        for t in tasks:
            for k, v in t.items():
                t[k] = serialize_datetime(v)
        return jsonify(tasks), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/tasks', methods=['POST'])
@token_required
def create_task(current_user):
    """Create a new task."""
    try:
        data = request.json
        farm_id = data.get('farm_id')
        if not farm_id:
            return jsonify({'error': 'farm_id is required'}), 400
            
        query = """
            INSERT INTO HOUSEKEEPING_T (
                POND_ID, FARM_ID, JOB_ID, TASK_TYPE, TASK_DETAIL, AREA, 
                ASSIGNED_TO, ASSIGNED_BY, ASSIGNED_DATE, DUE_DATE, 
                CHEMICALS_USED, NOTES, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            data.get('pond_id'), farm_id, data.get('job_id'), data.get('task_type'),
            data.get('task_detail'), data.get('area'), data.get('assigned_to'),
            data.get('assigned_by'), data.get('assigned_date'), data.get('due_date'),
            data.get('chemicals_used'), data.get('notes'), current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Task created successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/tasks/<int:hk_id>/complete', methods=['PUT'])
@token_required
def complete_task(current_user, hk_id):
    """Mark task as completed."""
    try:
        data = request.json
        completed_by = data.get('completed_by')
        completion_notes = data.get('completion_notes')
        
        query = """
            UPDATE HOUSEKEEPING_T 
            SET COMPLETED = 1, COMPLETED_BY = %s, COMPLETED_ON = NOW(), 
                COMPLETION_NOTES = %s, UPDATED_BY = %s, UPDATED_ON = NOW()
            WHERE HK_ID = %s
        """
        params = (completed_by, completion_notes, current_user['login_id'], hk_id)
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Task marked as completed'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@staff_bp.route('/tasks/<int:hk_id>', methods=['DELETE'])
@token_required
def delete_task(current_user, hk_id):
    """Delete task."""
    try:
        query = "DELETE FROM HOUSEKEEPING_T WHERE HK_ID = %s"
        execute_query(query, (hk_id,), commit=True)
        return jsonify({'message': 'Task deleted successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
