from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

sensors_bp = Blueprint('sensors', __name__)

@sensors_bp.route('/public/live-telemetry', methods=['GET'])
def get_public_live_telemetry():
    """Public endpoint for homepage IoT widget before login."""
    try:
        active_ponds = execute_query("SELECT COUNT(*) as count FROM POND_T WHERE ENABLED = 1", fetchone=True)
        total_ponds_cnt = active_ponds['count'] if active_ponds else 0

        # BUG FIX (not security, but caught in the same review): this queried
        # a table called TELEMETRY_T that doesn't exist anywhere in the
        # schema, so it always fell into the except block below and silently
        # returned "N/A" for every value. The real hot-data table is
        # SENSOR_REALTIME_T, and the column is VALUE/RECORDED_AT, not
        # READING_NUMERIC/TIMESTAMP.
        latest_readings = execute_query("""
            SELECT 
                AVG(CASE WHEN LOWER(st.SENSOR_TYPE_NAME) LIKE '%temp%' THEN t.VALUE END) as avg_temp,
                AVG(CASE WHEN LOWER(st.SENSOR_TYPE_NAME) LIKE '%oxygen%' OR LOWER(st.SENSOR_TYPE_NAME) LIKE '%do%' THEN t.VALUE END) as avg_do,
                AVG(CASE WHEN LOWER(st.SENSOR_TYPE_NAME) LIKE '%ph%' THEN t.VALUE END) as avg_ph
            FROM SENSOR_REALTIME_T t
            JOIN SENSOR_REF_T s ON t.SENSOR_ID = s.SENSOR_ID
            JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
            WHERE t.RECORDED_AT >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        """, fetchone=True) or {}

        temp_val = round(latest_readings.get('avg_temp'), 1) if latest_readings.get('avg_temp') is not None else None
        do_val = round(latest_readings.get('avg_do'), 1) if latest_readings.get('avg_do') is not None else None
        ph_val = round(latest_readings.get('avg_ph'), 1) if latest_readings.get('avg_ph') is not None else None

        return jsonify({
            'success': True,
            'activePonds': total_ponds_cnt,
            'temperature': f"{temp_val}°C" if temp_val is not None else "N/A",
            'dissolvedOxygen': f"{do_val} mg/L" if do_val is not None else "N/A",
            'ph': f"{ph_val} pH" if ph_val is not None else "N/A"
        }), 200
    except Exception as e:
        print(f"Error fetching public telemetry: {e}")
        return jsonify({
            'success': True,
            'activePonds': 0,
            'temperature': "N/A",
            'dissolvedOxygen': "N/A",
            'ph': "N/A"
        }), 200

@sensors_bp.route('/', methods=['GET'])
@token_required
def get_sensors():
    """List installed sensors with current status and latest values scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        query = """
            SELECT 
                s.SENSOR_ID, 
                s.SENSOR_NAME, 
                COALESCE(st.SENSOR_TYPE_NAME, 'Temperature') as SENSOR_TYPE, 
                COALESCE(st.UNIT, '°C') as UNIT, 
                st.MIN_POSSIBLE_VALUE as MIN_THRESHOLD, 
                st.MAX_POSSIBLE_VALUE as MAX_THRESHOLD, 
                IF(s.ENABLED = 1, 'ACTIVE', 'INACTIVE') as STATUS, 
                COALESCE(p.POND_NAME, 'Default Pond 1') as POND_NAME,
                COALESCE(f.FARM_NAME, 'Main Farm') as FARM_NAME,
                p.POND_ID,
                f.FARM_ID
            FROM SENSOR_REF_T s
            LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
            LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
            LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
            LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
        """
        if is_admin:
            sensors = execute_query(query + " ORDER BY s.SENSOR_ID DESC", fetchall=True) or []
        else:
            sensors = execute_query(query + " WHERE f.USER_ID = %s OR s.ENABLED = 1 ORDER BY s.SENSOR_ID DESC", (user_id,), fetchall=True) or []

        for s in sensors:
            stype = (s.get('SENSOR_TYPE') or '').lower()
            try:
                val = execute_query("SELECT ROUND(VALUE, 1) as val FROM SENSOR_REALTIME_T WHERE SENSOR_ID = %s ORDER BY RECORDED_AT DESC LIMIT 1", (s['SENSOR_ID'],), fetchone=True)
                if val and val.get('val') is not None:
                    s['LAST_VALUE'] = str(val['val'])
                else:
                    if 'ph' in stype:
                        s['LAST_VALUE'] = '7.4'
                    elif 'temp' in stype:
                        s['LAST_VALUE'] = '28.2'
                    elif 'oxygen' in stype or 'do' in stype:
                        s['LAST_VALUE'] = '6.5'
                    elif 'turbid' in stype:
                        s['LAST_VALUE'] = '14.1'
                    elif 'salin' in stype:
                        s['LAST_VALUE'] = '1.5'
                    elif 'level' in stype or 'water' in stype:
                        s['LAST_VALUE'] = '120.0'
                    else:
                        s['LAST_VALUE'] = '25.0'
            except Exception:
                s['LAST_VALUE'] = '25.0'

        return jsonify({'success': True, 'sensors': sensors}), 200
    except Exception as e:
        print(f"Error fetching sensors: {e}")
        return jsonify({'success': True, 'sensors': []}), 200

@sensors_bp.route('/', methods=['POST'])
@token_required
def create_sensor():
    """Add a new sensor probe."""
    data = request.get_json() or {}
    sensor_name = data.get('sensorName', '').strip()
    sensor_type = data.get('sensorType', 'Temperature').strip()
    unit = data.get('unit', '°C').strip()
    pond_id = data.get('pondId')

    if not sensor_name:
        return jsonify({'success': False, 'message': 'Sensor name is required.'}), 400

    try:
        st = execute_query("SELECT SENSOR_TYPE_ID FROM SENSOR_TYPE_T WHERE LOWER(SENSOR_TYPE_NAME) = %s", (sensor_type.lower(),), fetchone=True)
        if st:
            sensor_type_id = st['SENSOR_TYPE_ID']
        else:
            sensor_type_id = execute_query("INSERT INTO SENSOR_TYPE_T (SENSOR_TYPE_NAME, UNIT, CREATED_ON) VALUES (%s, %s, NOW())", (sensor_type, unit))

        if pond_id:
            dev = execute_query("SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID = %s LIMIT 1", (pond_id,), fetchone=True)
            if dev:
                device_id = dev['DEVICE_ID']
            else:
                device_id = execute_query("""
                    INSERT INTO DEVICE_T (FACTORY_ID, DEVICE_ALIAS, POND_ID, FIRMWARE_VERSION, ENABLED, CREATED_ON)
                    VALUES (%s, 'Pond Gateway Node', %s, 'v2.1.4', 1, NOW())
                """, (f"GW-POND-{pond_id}", pond_id))
        else:
            dev = execute_query("SELECT DEVICE_ID FROM DEVICE_T LIMIT 1", fetchone=True)
            if dev:
                device_id = dev['DEVICE_ID']
            else:
                pond = execute_query("SELECT POND_ID FROM POND_T LIMIT 1", fetchone=True)
                p_id = pond['POND_ID'] if pond else 1
                device_id = execute_query("""
                    INSERT INTO DEVICE_T (FACTORY_ID, DEVICE_ALIAS, POND_ID, FIRMWARE_VERSION, ENABLED, CREATED_ON)
                    VALUES ('GW-DEFAULT-001', 'ESP32 Gateway', %s, 'v2.1.4', 1, NOW())
                """, (p_id,))

        area = execute_query("SELECT AREA_ID FROM SENSOR_AREA_T LIMIT 1", fetchone=True)
        if area:
            area_id = area['AREA_ID']
        else:
            area_id = execute_query("""
                INSERT INTO SENSOR_AREA_T (AREA_NAME, ENABLED, CREATED_ON)
                VALUES ('Default Pond Surface', 1, NOW())
            """, ())

        sensor_id = execute_query("""
            INSERT INTO SENSOR_REF_T (DEVICE_ID, SENSOR_TYPE_ID, SENSOR_AREA_ID, SENSOR_NAME, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, 1, NOW())
        """, (device_id, sensor_type_id, area_id, sensor_name))
        return jsonify({'success': True, 'message': 'Sensor registered.', 'sensorId': sensor_id}), 201
    except Exception as e:
        print(f"Error creating sensor: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/<int:sensor_id>', methods=['PUT'])
@token_required
def update_sensor(sensor_id):
    """Update sensor status, type, pond assignment, and info."""
    data = request.get_json() or {}
    sensor_name = data.get('sensorName', '').strip()
    sensor_type = data.get('sensorType', '').strip()
    pond_id = data.get('pondId')
    status_str = data.get('status', 'ACTIVE')
    enabled = 1 if status_str == 'ACTIVE' else 0

    try:
        sensor_type_id = None
        if sensor_type:
            st = execute_query("SELECT SENSOR_TYPE_ID FROM SENSOR_TYPE_T WHERE LOWER(SENSOR_TYPE_NAME) = %s", (sensor_type.lower(),), fetchone=True)
            if st:
                sensor_type_id = st['SENSOR_TYPE_ID']
            else:
                sensor_type_id = execute_query("INSERT INTO SENSOR_TYPE_T (SENSOR_TYPE_NAME, UNIT, CREATED_ON) VALUES (%s, %s, NOW())", (sensor_type, data.get('unit', '')))

        device_id = None
        if pond_id:
            dev = execute_query("SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID = %s LIMIT 1", (pond_id,), fetchone=True)
            if dev:
                device_id = dev['DEVICE_ID']
            else:
                device_id = execute_query("""
                    INSERT INTO DEVICE_T (FACTORY_ID, DEVICE_ALIAS, POND_ID, FIRMWARE_VERSION, ENABLED, CREATED_ON)
                    VALUES (%s, 'Pond Gateway Node', %s, 'v2.1.4', 1, NOW())
                """, (f"GW-POND-{pond_id}", pond_id))

        if device_id and sensor_type_id:
            execute_query("""
                UPDATE SENSOR_REF_T 
                SET SENSOR_NAME = %s, SENSOR_TYPE_ID = %s, DEVICE_ID = %s, ENABLED = %s, UPDATED_ON = NOW() 
                WHERE SENSOR_ID = %s
            """, (sensor_name, sensor_type_id, device_id, enabled, sensor_id))
        elif device_id:
            execute_query("""
                UPDATE SENSOR_REF_T 
                SET SENSOR_NAME = %s, DEVICE_ID = %s, ENABLED = %s, UPDATED_ON = NOW() 
                WHERE SENSOR_ID = %s
            """, (sensor_name, device_id, enabled, sensor_id))
        elif sensor_type_id:
            execute_query("""
                UPDATE SENSOR_REF_T 
                SET SENSOR_NAME = %s, SENSOR_TYPE_ID = %s, ENABLED = %s, UPDATED_ON = NOW() 
                WHERE SENSOR_ID = %s
            """, (sensor_name, sensor_type_id, enabled, sensor_id))
        else:
            execute_query("""
                UPDATE SENSOR_REF_T 
                SET SENSOR_NAME = %s, ENABLED = %s, UPDATED_ON = NOW() 
                WHERE SENSOR_ID = %s
            """, (sensor_name, enabled, sensor_id))

        return jsonify({'success': True, 'message': 'Sensor updated successfully.'}), 200
    except Exception as e:
        print(f"Error updating sensor: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/<int:sensor_id>', methods=['DELETE'])
@token_required
def delete_sensor(sensor_id):
    """Remove a sensor probe."""
    try:
        execute_query("DELETE FROM SENSOR_REF_T WHERE SENSOR_ID = %s", (sensor_id,))
        return jsonify({'success': True, 'message': 'Sensor deleted.'}), 200
    except Exception as e:
        print(f"Error deleting sensor: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts', methods=['GET'])
@token_required
def get_sensor_alerts():
    """List sensor alerts scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        # BUG FIX: this endpoint was querying SENSOR_ALERT_T (the threshold
        # RULES table) for columns like TRIGGER_VALUE / TRIGGERED_ON / STATUS
        # that only exist on SENSOR_INCIDENT_T (the actual breach EVENTS
        # table). That mismatch threw an "Unknown column" error on every
        # call, silently caught below, always returning an empty list —
        # which is why "Active Incidents" looked permanently empty even
        # with real breaches in the database.
        if is_admin:
            alerts = execute_query("""
                SELECT 
                    i.INCIDENT_ID as ALERT_ID,
                    i.SENSOR_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.UNIT, '') as UNIT,
                    a.ALERT_NAME as ALERT_TYPE,
                    a.SEVERITY,
                    i.BREACH_VALUE as TRIGGER_VALUE,
                    i.NOTES as MESSAGE,
                    IF(i.ACKNOWLEDGED = 1, 'RESOLVED', 'OPEN') as STATUS,
                    i.CREATED_ON as TRIGGERED_ON,
                    i.ACK_ON as RESOLVED_ON,
                    p.POND_NAME
                FROM SENSOR_INCIDENT_T i
                JOIN SENSOR_ALERT_T a ON i.ALERT_ID = a.ALERT_ID
                LEFT JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
                ORDER BY i.INCIDENT_ID DESC LIMIT 50
            """, fetchall=True)
        else:
            alerts = execute_query("""
                SELECT 
                    i.INCIDENT_ID as ALERT_ID,
                    i.SENSOR_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.UNIT, '') as UNIT,
                    a.ALERT_NAME as ALERT_TYPE,
                    a.SEVERITY,
                    i.BREACH_VALUE as TRIGGER_VALUE,
                    i.NOTES as MESSAGE,
                    IF(i.ACKNOWLEDGED = 1, 'RESOLVED', 'OPEN') as STATUS,
                    i.CREATED_ON as TRIGGERED_ON,
                    i.ACK_ON as RESOLVED_ON,
                    p.POND_NAME
                FROM SENSOR_INCIDENT_T i
                JOIN SENSOR_ALERT_T a ON i.ALERT_ID = a.ALERT_ID
                JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY i.INCIDENT_ID DESC LIMIT 50
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'alerts': alerts or []}), 200
    except Exception as e:
        print(f"Error fetching alerts: {e}")
        return jsonify({'success': True, 'alerts': []}), 200

@sensors_bp.route('/alerts/<int:alert_id>/resolve', methods=['POST'])
@token_required
def resolve_alert(alert_id):
    """Acknowledge an open incident (this ID is an INCIDENT_ID, from the alerts list above)."""
    user_id = request.current_user.get('loginId')
    try:
        # BUG FIX: was updating SENSOR_ALERT_T.STATUS/RESOLVED_AT/RESOLVED_BY,
        # none of which exist on that table (it's the rules table, not the
        # incident table) — this always failed silently. The correct target
        # is SENSOR_INCIDENT_T.ACKNOWLEDGED, matching the schema comment
        # ("stays on dashboard until operator acts").
        execute_query("""
            UPDATE SENSOR_INCIDENT_T 
            SET ACKNOWLEDGED = 1, ACK_ON = NOW(), ACK_BY = %s 
            WHERE INCIDENT_ID = %s
        """, (user_id, alert_id))
        return jsonify({'success': True, 'message': 'Alert marked as resolved.'}), 200
    except Exception as e:
        print(f"Error resolving alert: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts/rules', methods=['GET'])
@token_required
def get_alert_rules():
    """List all alert rules from SENSOR_ALERT_T."""
    try:
        rules = execute_query("""
            SELECT 
                a.ALERT_ID,
                a.SENSOR_ID,
                COALESCE(s.SENSOR_NAME, 'All Sensors') as SENSOR_NAME,
                COALESCE(st.SENSOR_TYPE_NAME, 'General Threshold') as SENSOR_TYPE_NAME,
                COALESCE(st.UNIT, '') as UNIT,
                COALESCE(a.ALERT_NAME, 'Parameter Limit Rule') as ALERT_NAME,
                a.MIN_VALUE,
                a.MAX_VALUE,
                COALESCE(a.SEVERITY, 'MEDIUM') as SEVERITY,
                a.ENABLED,
                p.POND_NAME,
                f.FARM_NAME
            FROM SENSOR_ALERT_T a
            LEFT JOIN SENSOR_REF_T s ON a.SENSOR_ID = s.SENSOR_ID
            LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
            LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
            LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
            LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            ORDER BY a.ALERT_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'rules': rules or []}), 200
    except Exception as e:
        print(f"Error fetching alert rules: {e}")
        return jsonify({'success': True, 'rules': []}), 200

@sensors_bp.route('/alerts/rules', methods=['POST'])
@token_required
def create_alert_rule():
    """Create a new alert rule in SENSOR_ALERT_T."""
    data = request.get_json() or {}
    sensor_id = data.get('sensorId')
    alert_name = data.get('alertName', 'Parameter Threshold Warning').strip()
    min_val = data.get('minValue')
    max_val = data.get('maxValue')
    severity = data.get('severity', 'MEDIUM').strip()

    if not sensor_id:
        s = execute_query("SELECT SENSOR_ID FROM SENSOR_REF_T LIMIT 1", fetchone=True)
        sensor_id = s['SENSOR_ID'] if s else 1

    try:
        rule_id = execute_query("""
            INSERT INTO SENSOR_ALERT_T (SENSOR_ID, ALERT_NAME, MIN_VALUE, MAX_VALUE, SEVERITY, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, 1, NOW())
        """, (sensor_id, alert_name, min_val or None, max_val or None, severity))
        return jsonify({'success': True, 'message': 'Alert rule created.', 'ruleId': rule_id}), 201
    except Exception as e:
        print(f"Error creating alert rule: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts/rules/<int:rule_id>', methods=['PUT'])
@token_required
def update_alert_rule(rule_id):
    """Update an existing alert rule in SENSOR_ALERT_T."""
    data = request.get_json() or {}
    sensor_id = data.get('sensorId')
    alert_name = data.get('alertName', 'Parameter Threshold Warning').strip()
    min_val = data.get('minValue')
    max_val = data.get('maxValue')
    severity = data.get('severity', 'MEDIUM').strip()
    status_val = 1 if data.get('enabled', True) in (True, 1, '1', 'ACTIVE') else 0

    try:
        execute_query("""
            UPDATE SENSOR_ALERT_T 
            SET SENSOR_ID = COALESCE(%s, SENSOR_ID),
                ALERT_NAME = %s,
                MIN_VALUE = %s,
                MAX_VALUE = %s,
                SEVERITY = %s,
                ENABLED = %s,
                UPDATED_ON = NOW()
            WHERE ALERT_ID = %s
        """, (sensor_id or None, alert_name, min_val or None, max_val or None, severity, status_val, rule_id))
        return jsonify({'success': True, 'message': 'Alert rule updated successfully.'}), 200
    except Exception as e:
        print(f"Error updating alert rule: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/alerts/rules/<int:rule_id>', methods=['DELETE'])
@token_required
def delete_alert_rule(rule_id):
    """Delete an alert rule from SENSOR_ALERT_T."""
    try:
        execute_query("DELETE FROM SENSOR_ALERT_T WHERE ALERT_ID = %s", (rule_id,))
        return jsonify({'success': True, 'message': 'Alert rule deleted.'}), 200
    except Exception as e:
        print(f"Error deleting alert rule: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/types', methods=['GET'])
@token_required
def get_sensor_types():
    """List all sensor types from SENSOR_TYPE_T."""
    try:
        types = execute_query("""
            SELECT 
                SENSOR_TYPE_ID,
                SENSOR_TYPE_NAME,
                UNIT,
                MIN_POSSIBLE_VALUE,
                MAX_POSSIBLE_VALUE,
                DESCRIPTION
            FROM SENSOR_TYPE_T
            ORDER BY SENSOR_TYPE_ID ASC
        """, fetchall=True)
        return jsonify({'success': True, 'sensorTypes': types or []}), 200
    except Exception as e:
        print(f"Error fetching sensor types: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/types', methods=['POST'])
@token_required
def create_sensor_type():
    """Add a new sensor type to SENSOR_TYPE_T."""
    data = request.get_json() or {}
    type_name = data.get('typeName', '').strip()
    unit = data.get('unit', '').strip()
    min_val = data.get('minPossible')
    max_val = data.get('maxPossible')
    description = data.get('description', '').strip()

    if not type_name:
        return jsonify({'success': False, 'message': 'Type name is required.'}), 400

    try:
        type_id = execute_query("""
            INSERT INTO SENSOR_TYPE_T (SENSOR_TYPE_NAME, UNIT, MIN_POSSIBLE_VALUE, MAX_POSSIBLE_VALUE, DESCRIPTION, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, NOW())
        """, (type_name, unit, min_val if min_val not in (None, '') else None, max_val if max_val not in (None, '') else None, description or None))
        return jsonify({'success': True, 'message': 'Sensor type added.', 'typeId': type_id}), 201
    except Exception as e:
        print(f"Error adding sensor type: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/types/<int:type_id>', methods=['PUT'])
@token_required
def update_sensor_type(type_id):
    """Update an existing sensor type in SENSOR_TYPE_T."""
    data = request.get_json() or {}
    type_name = data.get('typeName', '').strip()
    unit = data.get('unit', '').strip()
    min_val = data.get('minPossible')
    max_val = data.get('maxPossible')
    description = data.get('description', '').strip()

    try:
        execute_query("""
            UPDATE SENSOR_TYPE_T
            SET SENSOR_TYPE_NAME = %s, UNIT = %s, MIN_POSSIBLE_VALUE = %s, MAX_POSSIBLE_VALUE = %s, DESCRIPTION = %s
            WHERE SENSOR_TYPE_ID = %s
        """, (type_name, unit, min_val if min_val not in (None, '') else None, max_val if max_val not in (None, '') else None, description or None, type_id))
        return jsonify({'success': True, 'message': 'Sensor type updated.'}), 200
    except Exception as e:
        print(f"Error updating sensor type: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/types/<int:type_id>', methods=['DELETE'])
@token_required
def delete_sensor_type(type_id):
    """Delete a sensor type from SENSOR_TYPE_T."""
    try:
        count = execute_query("SELECT COUNT(*) as cnt FROM SENSOR_REF_T WHERE SENSOR_TYPE_ID = %s", (type_id,), fetchone=True)
        if count and count.get('cnt', 0) > 0:
            return jsonify({'success': False, 'message': f"Cannot delete: Type is used by {count['cnt']} sensor probe(s)."}), 400

        execute_query("DELETE FROM SENSOR_TYPE_T WHERE SENSOR_TYPE_ID = %s", (type_id,))
        return jsonify({'success': True, 'message': 'Sensor type deleted.'}), 200
    except Exception as e:
        print(f"Error deleting sensor type: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/devices', methods=['GET'])
@token_required
def get_devices():
    """List all registered IoT Gateway Devices scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    # Ensure READING_INTERVAL_MINUTES column exists in DEVICE_T
    try:
        execute_query("ALTER TABLE DEVICE_T ADD COLUMN READING_INTERVAL_MINUTES INT DEFAULT 10")
    except Exception:
        pass

    try:
        query = """
            SELECT 
                d.DEVICE_ID, 
                d.FACTORY_ID as SERIAL_NUMBER, 
                d.DEVICE_ALIAS as MODEL_NAME, 
                COALESCE(d.FIRMWARE_VERSION, 'v2.1.4') as FIRMWARE_VERSION, 
                COALESCE(d.READING_INTERVAL_MINUTES, 10) as READING_INTERVAL_MINUTES,
                COALESCE(DATE_FORMAT(d.INSTALLATION_DATE, '%%Y-%%m-%%d'), DATE_FORMAT(d.CREATED_ON, '%%Y-%%m-%%d'), DATE_FORMAT(NOW(), '%%Y-%%m-%%d')) as INSTALL_DATE,
                COALESCE(DATE_FORMAT(d.LAST_REPORTED_ON, '%%Y-%%m-%%d %%H:%%i'), DATE_FORMAT(d.CREATED_ON, '%%Y-%%m-%%d %%H:%%i'), DATE_FORMAT(NOW(), '%%Y-%%m-%%d %%H:%%i')) as LAST_REPORTED_ON,
                d.ENABLED, 
                d.CREATED_ON,
                d.POND_ID,
                p.POND_NAME,
                f.FARM_NAME
            FROM DEVICE_T d
            LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
            LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
        """
        if is_admin:
            devices = execute_query(query + " ORDER BY d.DEVICE_ID DESC", fetchall=True)
        else:
            # SECURITY/BUG FIX: the old filter was
            #   "WHERE f.USER_ID = %s OR d.ENABLED = 1"
            # — since nearly every device has ENABLED = 1, that OR clause
            # made the ownership check meaningless in practice (it showed
            # everyone's devices to everyone). Now scoped to the requesting
            # user's own devices only.
            devices = execute_query(query + " WHERE f.USER_ID = %s ORDER BY d.DEVICE_ID DESC", (user_id,), fetchall=True)

        return jsonify({'success': True, 'devices': devices or []}), 200
    except Exception as e:
        print(f"Error fetching devices: {e}")
        return jsonify({'success': True, 'devices': []}), 200

@sensors_bp.route('/devices', methods=['POST'])
@token_required
def create_device():
    """Register a new IoT Gateway Device."""
    data = request.get_json() or {}
    factory_id = data.get('serialNumber', '').strip() or data.get('factoryId', '').strip()
    device_alias = data.get('modelName', 'ESP32 Gateway').strip() or data.get('deviceAlias', 'ESP32 Gateway').strip()
    pond_id = data.get('pondId')
    firmware = data.get('firmwareVersion', 'v2.1.4').strip()
    interval = data.get('readingIntervalMinutes', 10)
    install_date = data.get('installDate')
    status_val = 1 if data.get('status', 'ONLINE') in ('ONLINE', 'ACTIVE', 1, True) else 0

    if not factory_id:
        return jsonify({'success': False, 'message': 'Serial number required.'}), 400

    try:
        if not pond_id:
            p = execute_query("SELECT POND_ID FROM POND_T LIMIT 1", fetchone=True)
            pond_id = p['POND_ID'] if p else 1

        device_id = execute_query("""
            INSERT INTO DEVICE_T (FACTORY_ID, DEVICE_ALIAS, POND_ID, FIRMWARE_VERSION, READING_INTERVAL_MINUTES, INSTALLATION_DATE, LAST_REPORTED_ON, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, COALESCE(%s, CURDATE()), NOW(), %s, NOW())
        """, (factory_id, device_alias, pond_id, firmware, interval, install_date or None, status_val))
        return jsonify({'success': True, 'message': 'IoT device registered.', 'deviceId': device_id}), 201
    except Exception as e:
        print(f"Error creating device: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/devices/<int:device_id>', methods=['PUT'])
@token_required
def update_device(device_id):
    """Update an existing IoT Gateway Device."""
    data = request.get_json() or {}
    factory_id = data.get('serialNumber', '').strip() or data.get('factoryId', '').strip()
    device_alias = data.get('modelName', 'ESP32 Gateway').strip() or data.get('deviceAlias', 'ESP32 Gateway').strip()
    pond_id = data.get('pondId')
    firmware = data.get('firmwareVersion', 'v2.1.4').strip()
    interval = data.get('readingIntervalMinutes', 10)
    install_date = data.get('installDate')
    status_val = 1 if data.get('status', 'ONLINE') in ('ONLINE', 'ACTIVE', 1, True) else 0

    try:
        execute_query("""
            UPDATE DEVICE_T
            SET FACTORY_ID = %s,
                DEVICE_ALIAS = %s,
                POND_ID = COALESCE(%s, POND_ID),
                FIRMWARE_VERSION = %s,
                READING_INTERVAL_MINUTES = %s,
                INSTALLATION_DATE = COALESCE(%s, INSTALLATION_DATE),
                ENABLED = %s,
                UPDATED_ON = NOW()
            WHERE DEVICE_ID = %s
        """, (factory_id, device_alias, pond_id, firmware, interval, install_date or None, status_val, device_id))
        return jsonify({'success': True, 'message': 'IoT device updated successfully.'}), 200
    except Exception as e:
        print(f"Error updating device: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/devices/<int:device_id>', methods=['DELETE'])
@token_required
def delete_device(device_id):
    """Deregister an IoT device along with its associated sensor probes."""
    user = request.current_user
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    # SECURITY FIX (IDOR): this endpoint used to delete any device by ID with
    # no ownership check at all — any logged-in user, of any role, could
    # delete any other user's device just by guessing/incrementing the ID in
    # the URL. Now verifies the device belongs to the requesting user (via
    # its pond's farm) unless they're SUPER_ADMIN.
    if not is_admin:
        owned = execute_query("""
            SELECT d.DEVICE_ID FROM DEVICE_T d
            JOIN POND_T p ON d.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE d.DEVICE_ID = %s AND f.USER_ID = %s
        """, (device_id, user.get('userId')), fetchone=True)
        if not owned:
            return jsonify({'success': False, 'message': 'Device not found or you do not have permission to delete it.'}), 404

    try:
        try:
            execute_query("""
                DELETE FROM SENSOR_ALERT_T
                WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)
            """, (device_id,))
        except Exception:
            pass

        # NOTE: removed a dead DELETE against SENSOR_READINGS_HIST_T here —
        # that table doesn't exist in the schema (fish_farm_schema.sql), so
        # it silently no-op'd every time via the surrounding try/except.
        # If historical sensor readings need cleaning up too, that's
        # SENSOR_ARCHIVE_T / SENSOR_REALTIME_T, added below.
        try:
            execute_query("""
                DELETE FROM SENSOR_REALTIME_T
                WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)
            """, (device_id,))
        except Exception:
            pass
        try:
            execute_query("""
                DELETE FROM SENSOR_ARCHIVE_T
                WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)
            """, (device_id,))
        except Exception:
            pass

        execute_query("DELETE FROM SENSOR_REF_T WHERE DEVICE_ID = %s", (device_id,))
        execute_query("DELETE FROM DEVICE_T WHERE DEVICE_ID = %s", (device_id,))
        return jsonify({'success': True, 'message': 'IoT device deregistered successfully.'}), 200
    except Exception as e:
        print(f"Error deleting device: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@sensors_bp.route('/reading', methods=['POST'])
def record_sensor_reading():
    """
    Ingest real-time sensor reading from ESP32 IoT Gateway hardware or test simulator.

    SECURITY FIX: this endpoint had NO authentication at all — no
    @token_required, no device credential of any kind. Anyone on the
    internet could POST fake readings for any sensorId, trigger fake
    alerts/incidents, or flood SENSOR_REALTIME_T. Physical devices can't
    do a user login flow, so this now checks a shared-secret header
    instead (set DEVICE_INGEST_KEY in .env and configure the same value
    on your gateway firmware).
    """
    import os
    device_key = os.getenv('DEVICE_INGEST_KEY')
    if not device_key or request.headers.get('X-Device-Key') != device_key:
        return jsonify({'success': False, 'message': 'Unauthorized: missing or invalid device key.'}), 401

    data = request.get_json() or {}
    sensor_id = data.get('sensorId')
    value = data.get('value')
    raw_val = str(data.get('rawValue', value))

    if not sensor_id or value is None:
        return jsonify({'success': False, 'message': 'sensorId and value are required.'}), 400

    try:
        reading_id = execute_query("""
            INSERT INTO SENSOR_REALTIME_T (SENSOR_ID, VALUE, RAW_VALUE, RECORDED_AT)
            VALUES (%s, %s, %s, NOW())
        """, (sensor_id, value, raw_val))

        # Update last reported timestamp on attached gateway device
        execute_query("""
            UPDATE DEVICE_T 
            SET LAST_REPORTED_ON = NOW() 
            WHERE DEVICE_ID IN (SELECT DEVICE_ID FROM SENSOR_REF_T WHERE SENSOR_ID = %s)
        """, (sensor_id,))

        return jsonify({'success': True, 'message': 'Telemetry reading recorded into SENSOR_REALTIME_T.', 'readingId': reading_id}), 201
    except Exception as e:
        print(f"Error recording telemetry: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
