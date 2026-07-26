from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

sensors_bp = Blueprint('sensors', __name__)

@sensors_bp.route('/', methods=['GET'])
@token_required
def get_sensors():
    """List installed sensors with current status and latest values."""
    try:
        sensors = execute_query("""
            SELECT 
                s.SENSOR_ID, 
                s.SENSOR_NAME, 
                s.SENSOR_TYPE, 
                s.UNIT, 
                s.MIN_THRESHOLD, 
                s.MAX_THRESHOLD, 
                s.STATUS, 
                p.POND_NAME,
                f.FARM_NAME
            FROM SENSOR_REF_T s
            LEFT JOIN SENSOR_AREA_T area ON s.AREA_ID = area.AREA_ID
            LEFT JOIN POND_T p ON area.POND_ID = p.POND_ID
            LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            ORDER BY s.SENSOR_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'sensors': sensors}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts', methods=['GET'])
@token_required
def get_sensor_alerts():
    """List sensor alerts (high/low thresholds exceeded)."""
    try:
        alerts = execute_query("""
            SELECT 
                a.ALERT_ID, 
                a.SENSOR_ID, 
                s.SENSOR_NAME, 
                s.UNIT,
                a.ALERT_TYPE, 
                a.TRIGGER_VALUE, 
                a.MESSAGE, 
                a.STATUS, 
                a.TRIGGERED_ON, 
                a.RESOLVED_ON,
                p.POND_NAME
            FROM SENSOR_ALERT_T a
            LEFT JOIN SENSOR_REF_T s ON a.SENSOR_ID = s.SENSOR_ID
            LEFT JOIN SENSOR_AREA_T area ON s.AREA_ID = area.AREA_ID
            LEFT JOIN POND_T p ON area.POND_ID = p.POND_ID
            ORDER BY a.TRIGGERED_ON DESC LIMIT 50
        """, fetchall=True)
        return jsonify({'success': True, 'alerts': alerts}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts/<int:alert_id>/resolve', methods=['POST'])
@token_required
def resolve_alert(alert_id):
    """Mark an open alert as RESOLVED."""
    user_id = request.current_user.get('loginId')
    try:
        execute_query("""
            UPDATE SENSOR_ALERT_T 
            SET STATUS = 'RESOLVED', RESOLVED_ON = NOW(), RESOLVED_BY = %s 
            WHERE ALERT_ID = %s
        """, (user_id, alert_id))
        return jsonify({'success': True, 'message': 'Alert marked as resolved.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/devices', methods=['GET'])
@token_required
def get_devices():
    """List all registered IoT Gateway Devices."""
    try:
        devices = execute_query("""
            SELECT 
                d.DEVICE_ID, 
                d.SERIAL_NUMBER, 
                d.MODEL_NAME, 
                d.FIRMWARE_VERSION, 
                d.IP_ADDRESS, 
                d.MAC_ADDRESS, 
                d.ENABLED, 
                d.CREATED_ON,
                p.POND_NAME
            FROM DEVICE_T d
            LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
            ORDER BY d.DEVICE_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'devices': devices}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
