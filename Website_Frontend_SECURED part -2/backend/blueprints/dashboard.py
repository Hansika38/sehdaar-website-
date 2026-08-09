from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/summary', methods=['GET'])
@token_required
def get_dashboard_summary():
    """Get high-level operational statistics for the dashboard scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    farms_count = 0
    ponds_count = 0
    sensors_count = 0
    active_alerts = 0
    staff_count = 0
    fish_count = 0

    try:
        if is_admin:
            res = execute_query("SELECT COUNT(*) as count FROM FARM_T", fetchone=True)
            farms_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            res = execute_query("SELECT COUNT(*) as count FROM POND_T", fetchone=True)
            ponds_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            sens_res = execute_query("SELECT COUNT(*) as count FROM SENSOR_REF_T WHERE ENABLED = 1", fetchone=True)
            sensors_count = (sens_res.get('count') or sens_res.get('COUNT') or 0) if sens_res else 0

            # BUG FIX: SENSOR_ALERT_T has no STATUS/general "active" concept
            # in the way this was being counted before (ENABLED just means
            # "this threshold rule is turned on", not "there's an active
            # breach") — switched to counting actual unacknowledged breach
            # events from SENSOR_INCIDENT_T, consistent with every other
            # "active alerts" figure in this codebase.
            res = execute_query("SELECT COUNT(*) as count FROM SENSOR_INCIDENT_T WHERE ACKNOWLEDGED = 0", fetchone=True)
            active_alerts = (res.get('count') or res.get('COUNT') or 0) if res else 0

            st_res = execute_query("SELECT COUNT(*) as count FROM STAFF_T WHERE ENABLED = 1", fetchone=True)
            staff_count = (st_res.get('count') or st_res.get('COUNT') or 0) if st_res else 0

            res = execute_query("SELECT COALESCE(SUM(QUANTITY), 0) as count FROM BATCH_T", fetchone=True)
            fish_count = int(res.get('count') or res.get('COUNT') or 0) if res else 0
        else:
            res = execute_query("SELECT COUNT(*) as count FROM FARM_T WHERE USER_ID = %s", (user_id,), fetchone=True)
            farms_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            res = execute_query("""
                SELECT COUNT(*) as count FROM POND_T p 
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID 
                WHERE f.USER_ID = %s
            """, (user_id,), fetchone=True)
            ponds_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            # SECURITY FIX (data scoping): sensor count and alert count below
            # previously ran the exact same unscoped, platform-wide query for
            # every user regardless of role — a regular farmer saw the total
            # sensor/alert counts across every other farm on the platform,
            # not just their own. Now scoped through DEVICE_T -> POND_T -> FARM_T.
            sens_res = execute_query("""
                SELECT COUNT(*) as count FROM SENSOR_REF_T s
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE s.ENABLED = 1 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            sensors_count = (sens_res.get('count') or sens_res.get('COUNT') or 0) if sens_res else 0

            res = execute_query("""
                SELECT COUNT(*) as count FROM SENSOR_INCIDENT_T i
                JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE i.ACKNOWLEDGED = 0 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            active_alerts = (res.get('count') or res.get('COUNT') or 0) if res else 0

            # SECURITY FIX: staff count also had no scoping — counted every
            # farm's staff platform-wide for any logged-in user.
            st_res = execute_query("""
                SELECT COUNT(*) as count FROM STAFF_T s
                JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
                WHERE s.ENABLED = 1 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            staff_count = (st_res.get('count') or st_res.get('COUNT') or 0) if st_res else 0

            res = execute_query("""
                SELECT COALESCE(SUM(b.QUANTITY), 0) as count FROM BATCH_T b
                JOIN POND_T p ON b.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
            """, (user_id,), fetchone=True)
            fish_count = int(res.get('count') or res.get('COUNT') or 0) if res else 0
    except Exception as e:
        print(f"Error fetching dashboard summary: {e}")

    return jsonify({
        'success': True,
        'summary': {
            'totalFarms': farms_count,
            'totalPonds': ponds_count,
            'totalSensors': sensors_count,
            'activeAlerts': active_alerts,
            'totalStaff': staff_count,
            'totalFish': fish_count
        }
    }), 200

@dashboard_bp.route('/live-metrics', methods=['GET'])
@token_required
def get_live_metrics():
    """Get latest sensor telemetry for dashboard graphs scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        # BUG FIX: SENSOR_AREA_T has no POND_ID column (it describes position
        # within a pond — "top / 0.5m depth" — not a pond reference). This
        # join always threw "Unknown column", which the try/except silently
        # swallowed into an empty metrics list — the dashboard graphs never
        # had data. Real path: SENSOR_REF_T.DEVICE_ID -> DEVICE_T.POND_ID.
        if is_admin:
            metrics = execute_query("""
                SELECT 
                    r.READING_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.SENSOR_TYPE_NAME, 'Temperature') as SENSOR_TYPE,
                    COALESCE(st.UNIT, '°C') as UNIT,
                    r.VALUE as VALUE,
                    DATE_FORMAT(r.RECORDED_AT, '%Y-%m-%d %H:%i') as READING_TIME,
                    p.POND_NAME
                FROM SENSOR_REALTIME_T r
                JOIN SENSOR_REF_T s ON r.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
                ORDER BY r.RECORDED_AT DESC LIMIT 100
            """, fetchall=True)
        else:
            metrics = execute_query("""
                SELECT 
                    r.READING_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.SENSOR_TYPE_NAME, 'Temperature') as SENSOR_TYPE,
                    COALESCE(st.UNIT, '°C') as UNIT,
                    r.VALUE as VALUE,
                    DATE_FORMAT(r.RECORDED_AT, '%Y-%m-%d %H:%i') as READING_TIME,
                    p.POND_NAME
                FROM SENSOR_REALTIME_T r
                JOIN SENSOR_REF_T s ON r.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
                LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY r.RECORDED_AT DESC LIMIT 100
            """, (user_id,), fetchall=True)
        return jsonify({'success': True, 'metrics': metrics or []}), 200
    except Exception as e:
        print(f"Error fetching live metrics: {e}")
        return jsonify({'success': True, 'metrics': []}), 200

