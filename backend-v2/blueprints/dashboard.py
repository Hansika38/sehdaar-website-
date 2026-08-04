from flask import Blueprint, jsonify
from db import execute_query
from security import token_required, build_farm_filter

dashboard_bp = Blueprint('dashboard', __name__)

def serialize_dt(val):
    if val is None: return None
    if hasattr(val, 'isoformat'): return val.isoformat()
    return str(val)

@dashboard_bp.route('/api/dashboard/summary', methods=['GET'])
@token_required
def get_dashboard_summary(current_user):
    """
    Returns counts: farms, ponds, sensors, open incidents, active staff.
    """
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        
        # Count Farms
        farm_query = f"SELECT COUNT(*) AS count FROM FARM_T f WHERE f.ENABLED = 1 {farm_filter}"
        farm_res = execute_query(farm_query, params)
        farm_count = farm_res[0]['count'] if farm_res else 0
        
        # Count Ponds
        pond_query = f"""
            SELECT COUNT(*) AS count 
            FROM POND_T p 
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID 
            WHERE p.ENABLED = 1 {farm_filter}
        """
        pond_res = execute_query(pond_query, params)
        pond_count = pond_res[0]['count'] if pond_res else 0
        
        # Count Sensors
        sensor_query = f"""
            SELECT COUNT(*) AS count 
            FROM SENSOR_REF_T sr
            JOIN DEVICE_T d ON sr.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE sr.ENABLED = 1 {farm_filter}
        """
        sensor_res = execute_query(sensor_query, params)
        sensor_count = sensor_res[0]['count'] if sensor_res else 0
        
        # Count Open Incidents
        incident_query = f"""
            SELECT COUNT(*) AS count 
            FROM SENSOR_INCIDENT_T si
            JOIN SENSOR_REF_T sr ON si.SENSOR_ID = sr.SENSOR_ID
            JOIN DEVICE_T d ON sr.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE si.ACKNOWLEDGED = 0 {farm_filter}
        """
        incident_res = execute_query(incident_query, params)
        incident_count = incident_res[0]['count'] if incident_res else 0
        
        # Count Active Staff
        staff_query = f"""
            SELECT COUNT(*) AS count 
            FROM STAFF_T s
            JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
            WHERE s.ENABLED = 1 {farm_filter}
        """
        staff_res = execute_query(staff_query, params)
        staff_count = staff_res[0]['count'] if staff_res else 0
        
        return jsonify({
            'success': True,
            'data': {
                'farms': farm_count,
                'ponds': pond_count,
                'sensors': sensor_count,
                'open_incidents': incident_count,
                'active_staff': staff_count
            }
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@dashboard_bp.route('/api/dashboard/live-metrics', methods=['GET'])
@token_required
def get_live_metrics(current_user):
    """
    Fetches latest 100 readings from SENSOR_REALTIME_T
    """
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        
        query = f"""
            SELECT 
                r.READING_ID, r.VALUE, r.RAW_VALUE, r.RECORDED_AT,
                sr.SENSOR_ID, sr.SENSOR_NAME,
                st.SENSOR_TYPE_NAME, st.UNIT,
                d.DEVICE_ALIAS,
                p.POND_NAME, p.POND_ID,
                f.FARM_NAME, f.FARM_ID
            FROM SENSOR_REALTIME_T r
            JOIN SENSOR_REF_T sr ON r.SENSOR_ID = sr.SENSOR_ID
            JOIN SENSOR_TYPE_T st ON sr.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
            JOIN DEVICE_T d ON sr.DEVICE_ID = d.DEVICE_ID
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE 1=1 {farm_filter}
            ORDER BY r.RECORDED_AT DESC
            LIMIT 100
        """
        
        readings = execute_query(query, params)
        
        for reading in readings:
            reading['RECORDED_AT'] = serialize_dt(reading.get('RECORDED_AT'))
            
        return jsonify({'success': True, 'data': readings}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
