from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, build_farm_filter
from datetime import date, datetime, timedelta

visitors_bp = Blueprint('visitors', __name__)

def serialize_datetime(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, timedelta):
        return str(obj)
    return obj

@visitors_bp.route('/', methods=['GET'])
@token_required
def get_visitors(current_user):
    """List visitors from VISITOR_LOG_T joined with FARM_T and STAFF_T."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='v')
        
        query = f"""
            SELECT v.VISIT_ID, v.FARM_ID, v.VISITOR_NAME, v.VISITOR_COMPANY, 
                   v.CONTACT_NUMBER, v.PURPOSE, v.VISIT_DATE, v.TIME_IN, v.TIME_OUT, 
                   v.HOST_STAFF_ID, v.NOTES, v.CREATED_ON, v.CREATED_BY, v.UPDATED_ON, 
                   v.UPDATED_BY, f.FARM_NAME, s.FIRST_NAME as HOST_FIRST_NAME, 
                   s.LAST_NAME as HOST_LAST_NAME
            FROM VISITOR_LOG_T v
            JOIN FARM_T f ON v.FARM_ID = f.FARM_ID
            LEFT JOIN STAFF_T s ON v.HOST_STAFF_ID = s.STAFF_ID
            WHERE 1=1 {farm_filter}
            ORDER BY v.VISIT_DATE DESC
        """
        
        visitors = execute_query(query, params)
        for v in visitors:
            for k, val in v.items():
                v[k] = serialize_datetime(val)
                
        return jsonify(visitors), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@visitors_bp.route('/check-in', methods=['POST'])
@token_required
def create_visitor(current_user):
    """Create visitor record."""
    try:
        data = request.json
        farm_id = data.get('farm_id')
        name = data.get('visitor_name')
        visit_date = data.get('visit_date')
        
        if not farm_id or not name or not visit_date:
            return jsonify({'error': 'farm_id, visitor_name, and visit_date are required'}), 400
            
        query = """
            INSERT INTO VISITOR_LOG_T (
                FARM_ID, VISITOR_NAME, VISITOR_COMPANY, CONTACT_NUMBER, 
                PURPOSE, VISIT_DATE, TIME_IN, TIME_OUT, HOST_STAFF_ID, 
                NOTES, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            farm_id, name, data.get('visitor_company'), data.get('contact_number'),
            data.get('purpose'), visit_date, data.get('time_in'), data.get('time_out'),
            data.get('host_staff_id'), data.get('notes'), current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Visitor checked in successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@visitors_bp.route('/<int:visit_id>/check-out', methods=['PUT'])
@token_required
def checkout_visitor(current_user, visit_id):
    """Set TIME_OUT=CURTIME()."""
    try:
        query = """
            UPDATE VISITOR_LOG_T 
            SET TIME_OUT = CURTIME(), UPDATED_BY = %s, UPDATED_ON = NOW()
            WHERE VISIT_ID = %s
        """
        execute_query(query, (current_user['login_id'], visit_id), commit=True)
        return jsonify({'message': 'Visitor checked out successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@visitors_bp.route('/feedback', methods=['GET'])
@token_required
def get_feedback(current_user):
    """List feedback from FEEDBACK_T."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='fb')
        
        query = f"SELECT * FROM FEEDBACK_T fb WHERE 1=1 {farm_filter}"
        feedbacks = execute_query(query, params)
        for fb in feedbacks:
            for k, val in fb.items():
                fb[k] = serialize_datetime(val)
                
        return jsonify(feedbacks), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@visitors_bp.route('/feedback', methods=['POST'])
@token_required
def submit_feedback(current_user):
    """Submit feedback."""
    try:
        data = request.json
        farm_id = data.get('farm_id')
        feedback_date = data.get('feedback_date')
        feedback_note = data.get('feedback_note')
        
        if not farm_id or not feedback_date or not feedback_note:
            return jsonify({'error': 'farm_id, feedback_date, and feedback_note are required'}), 400
            
        query = """
            INSERT INTO FEEDBACK_T (
                FARM_ID, VISIT_ID, SUBMITTED_BY, FEEDBACK_DATE, 
                FEEDBACK_NOTE, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s)
        """
        params = (
            farm_id, data.get('visit_id'), data.get('submitted_by'),
            feedback_date, feedback_note, current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Feedback submitted successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500
