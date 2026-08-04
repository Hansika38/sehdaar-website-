from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, rate_limit, build_farm_filter
from datetime import datetime

sensors_bp = Blueprint('sensors_bp', __name__, url_prefix='/api/sensors')

def serialize_dt(val):
    if val is None: return None
    if hasattr(val, 'isoformat'): return val.isoformat()
    return str(val)

def serialize_decimal(val):
    if val is None: return None
    return float(val)

@sensors_bp.route('/', methods=['GET'])
@token_required
def get_sensors(current_user):
    """List sensors from SENSOR_REF_T joined with SENSOR_TYPE_T and DEVICE_T -> POND_T -> FARM_T."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT s.*, st.SENSOR_TYPE_NAME, st.UNIT, d.DEVICE_ALIAS, d.POND_ID, p.POND_NAME, p.FARM_ID, fm.FARM_NAME
            FROM SENSOR_REF_T s
            JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
            JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            JOIN FARM_T fm ON p.FARM_ID = fm.FARM_ID
            WHERE {farm_filter}
        """
        results = execute_query(query, params)
        for row in results:
            for k, v in row.items():
                if hasattr(v, 'isoformat'): row[k] = serialize_dt(v)
                elif isinstance(v, float) or hasattr(v, 'quantize'): row[k] = serialize_decimal(v)
        return jsonify({"status": "success", "data": results}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@sensors_bp.route('/alerts', methods=['GET'])
@token_required
def get_alerts(current_user):
    """List alert rules from SENSOR_ALERT_T with sensor info. Tenant isolated."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT a.*, s.SENSOR_NAME, d.POND_ID
            FROM SENSOR_ALERT_T a
            JOIN SENSOR_REF_T s ON a.SENSOR_ID = s.SENSOR_ID
            JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            WHERE {farm_filter}
        """
        results = execute_query(query, params)
        for row in results:
            for k, v in row.items():
                if hasattr(v, 'isoformat'): row[k] = serialize_dt(v)
                elif isinstance(v, float) or hasattr(v, 'quantize'): row[k] = serialize_decimal(v)
        return jsonify({"status": "success", "data": results}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@sensors_bp.route('/incidents', methods=['GET'])
@token_required
def get_incidents(current_user):
    """List incidents from SENSOR_INCIDENT_T joined with SENSOR_ALERT_T and SENSOR_REF_T. Latest 50."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT i.*, a.ALERT_NAME, s.SENSOR_NAME, d.POND_ID
            FROM SENSOR_INCIDENT_T i
            JOIN SENSOR_ALERT_T a ON i.ALERT_ID = a.ALERT_ID
            JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
            JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            WHERE {farm_filter}
            ORDER BY i.CREATED_ON DESC LIMIT 50
        """
        results = execute_query(query, params)
        for row in results:
            for k, v in row.items():
                if hasattr(v, 'isoformat'): row[k] = serialize_dt(v)
                elif isinstance(v, float) or hasattr(v, 'quantize'): row[k] = serialize_decimal(v)
        return jsonify({"status": "success", "data": results}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@sensors_bp.route('/incidents/<int:incident_id>/acknowledge', methods=['POST'])
@token_required
def acknowledge_incident(current_user, incident_id):
    """Acknowledge incident by setting ACKNOWLEDGED=1, ACK_BY=userId, ACK_ON=NOW()."""
    try:
        query = """
            UPDATE SENSOR_INCIDENT_T
            SET ACKNOWLEDGED = 1, ACK_BY = %s, ACK_ON = %s
            WHERE INCIDENT_ID = %s
        """
        params = (current_user['user_id'], datetime.now(), incident_id)
        execute_query(query, params, commit=True)
        return jsonify({"status": "success", "message": "Incident acknowledged"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@sensors_bp.route('/devices', methods=['GET'])
@token_required
def get_devices(current_user):
    """List devices from DEVICE_T joined with POND_T. Tenant isolated."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT d.DEVICE_ID, d.POND_ID, d.USER_ID, d.FACTORY_ID, d.DEVICE_ALIAS,
                   d.LATITUDE, d.LONGITUDE, d.INSTALLATION_DATE, d.LAST_REPORTED_ON,
                   d.FIRMWARE_VERSION, d.ENABLED, d.CREATED_ON, p.POND_NAME
            FROM DEVICE_T d
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            WHERE {farm_filter}
        """
        results = execute_query(query, params)
        for row in results:
            for k, v in row.items():
                if hasattr(v, 'isoformat'): row[k] = serialize_dt(v)
                elif isinstance(v, float) or hasattr(v, 'quantize'): row[k] = serialize_decimal(v)
        return jsonify({"status": "success", "data": results}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@sensors_bp.route('/push', methods=['POST'])
@rate_limit('60 per minute')
def push_sensor_data():
    """Rate limited endpoint for IoT devices to POST sensor readings into SENSOR_REALTIME_T."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        sensor_id = data.get('sensor_id')
        value = data.get('value')
        raw_value = data.get('raw_value')
        recorded_at = data.get('recorded_at')
        
        if not sensor_id or recorded_at is None:
            return jsonify({"status": "error", "message": "sensor_id and recorded_at are required"}), 400
            
        query = """
            INSERT INTO SENSOR_REALTIME_T (SENSOR_ID, VALUE, RAW_VALUE, RECORDED_AT)
            VALUES (%s, %s, %s, %s)
        """
        params = (sensor_id, value, raw_value, recorded_at)
        execute_query(query, params, commit=True)
        return jsonify({"status": "success", "message": "Data pushed successfully"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
