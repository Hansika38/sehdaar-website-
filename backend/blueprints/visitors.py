from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

visitors_bp = Blueprint('visitors', __name__)

@visitors_bp.route('/', methods=['GET'])
@token_required
def get_visitors():
    """List visitor logbook entries."""
    try:
        visitors = execute_query("""
            SELECT 
                v.LOG_ID, 
                v.VISITOR_NAME, 
                v.ORGANIZATION, 
                v.MOBILE, 
                v.PURPOSE, 
                v.VEHICLE_NUMBER, 
                v.CHECK_IN_TIME, 
                v.CHECK_OUT_TIME, 
                f.FARM_NAME
            FROM VISITOR_LOG_T v
            LEFT JOIN FARM_T f ON v.FARM_ID = f.FARM_ID
            ORDER BY v.CHECK_IN_TIME DESC
        """, fetchall=True)
        return jsonify({'success': True, 'visitors': visitors}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@visitors_bp.route('/check-in', methods=['POST'])
@token_required
def check_in_visitor():
    """Record visitor check-in."""
    data = request.get_json() or {}
    visitor_name = data.get('visitorName', '').strip()
    organization = data.get('organization', '').strip()
    mobile = data.get('mobile', '').strip()
    purpose = data.get('purpose', '').strip()
    vehicle = data.get('vehicleNumber', '').strip()
    farm_id = data.get('farmId')

    if not visitor_name:
        return jsonify({'success': False, 'message': 'Visitor name required.'}), 400

    try:
        log_id = execute_query("""
            INSERT INTO VISITOR_LOG_T (VISITOR_NAME, ORGANIZATION, MOBILE, PURPOSE, VEHICLE_NUMBER, FARM_ID, CHECK_IN_TIME)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
        """, (visitor_name, organization, mobile, purpose, vehicle, farm_id))
        return jsonify({'success': True, 'message': 'Visitor checked in.', 'logId': log_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@visitors_bp.route('/<int:log_id>/check-out', methods=['POST'])
@token_required
def check_out_visitor(log_id):
    """Record visitor check-out time."""
    try:
        execute_query("UPDATE VISITOR_LOG_T SET CHECK_OUT_TIME = NOW() WHERE LOG_ID = %s", (log_id,))
        return jsonify({'success': True, 'message': 'Visitor checked out.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
