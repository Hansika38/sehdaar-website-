from flask import Blueprint, jsonify
from db import execute_query
from security import token_required

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/summary', methods=['GET'])
@token_required
def get_dashboard_summary():
    """Get high-level operational statistics for the dashboard."""
    try:
        farms_count = execute_query("SELECT COUNT(*) as count FROM FARM_T", fetchone=True).get('count', 0)
        ponds_count = execute_query("SELECT COUNT(*) as count FROM POND_T", fetchone=True).get('count', 0)
        sensors_count = execute_query("SELECT COUNT(*) as count FROM SENSOR_REF_T", fetchone=True).get('count', 0)
        active_alerts = execute_query("SELECT COUNT(*) as count FROM SENSOR_ALERT_T WHERE STATUS = 'OPEN'", fetchone=True).get('count', 0)
        staff_count = execute_query("SELECT COUNT(*) as count FROM STAFF_T WHERE ENABLED = 1", fetchone=True).get('count', 0)

        return jsonify({
            'success': True,
            'summary': {
                'totalFarms': farms_count,
                'totalPonds': ponds_count,
                'totalSensors': sensors_count,
                'activeAlerts': active_alerts,
                'totalStaff': staff_count
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@dashboard_bp.route('/live-metrics', methods=['GET'])
@token_required
def get_live_metrics():
    """Get latest sensor telemetry for dashboard graphs."""
    try:
        metrics = execute_query("""
            SELECT 
                r.READING_ID,
                s.SENSOR_NAME,
                s.SENSOR_TYPE,
                s.UNIT,
                r.VALUE,
                r.READING_TIME,
                p.POND_NAME
            FROM SENSOR_READING_T r
            JOIN SENSOR_REF_T s ON r.SENSOR_ID = s.SENSOR_ID
            LEFT JOIN SENSOR_AREA_T a ON s.AREA_ID = a.AREA_ID
            LEFT JOIN POND_T p ON a.POND_ID = p.POND_ID
            ORDER BY r.READING_TIME DESC LIMIT 100
        """, fetchall=True)
        return jsonify({'success': True, 'metrics': metrics}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
