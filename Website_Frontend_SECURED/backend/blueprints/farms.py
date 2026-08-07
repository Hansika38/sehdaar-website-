from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

farms_bp = Blueprint('farms', __name__)

@farms_bp.route('/', methods=['GET'])
@token_required
def get_farms():
    """Get list of farms with details scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')  # SECURITY FIX: was checking roleId == 2, which is FARMER, not admin — every farmer saw everyone's data

    try:
        if is_admin:
            farms = execute_query("""
                SELECT 
                    f.FARM_ID, 
                    f.FARM_NAME, 
                    COALESCE(f.ADDRESS, '') as LOCATION, 
                    f.FARM_TYPE,
                    COALESCE(f.TOTAL_AREA_ACRE, 0) as AREA_ACRES, 
                    f.LICENCE_NUMBER,
                    f.LICENCE_EXPIRY,
                    f.ENABLED,
                    u.DISPLAY_NAME as OWNER_NAME
                FROM FARM_T f
                LEFT JOIN USER_T u ON f.USER_ID = u.USER_ID
                ORDER BY f.FARM_ID DESC
            """, fetchall=True)
        else:
            farms = execute_query("""
                SELECT 
                    f.FARM_ID, 
                    f.FARM_NAME, 
                    COALESCE(f.ADDRESS, '') as LOCATION, 
                    f.FARM_TYPE,
                    COALESCE(f.TOTAL_AREA_ACRE, 0) as AREA_ACRES, 
                    f.LICENCE_NUMBER,
                    f.LICENCE_EXPIRY,
                    f.ENABLED,
                    u.DISPLAY_NAME as OWNER_NAME
                FROM FARM_T f
                LEFT JOIN USER_T u ON f.USER_ID = u.USER_ID
                WHERE f.USER_ID = %s
                ORDER BY f.FARM_ID DESC
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'farms': farms}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/', methods=['POST'])
@token_required
def create_farm():
    """Add a new farm."""
    data = request.get_json() or {}
    farm_name = data.get('farmName', '').strip()
    farm_type = data.get('farmType', 'MIXED').strip()
    location = data.get('location', '').strip()
    area_acres = data.get('areaAcres', 0)
    licence_no = data.get('licenceNumber', '').strip()
    licence_expiry = data.get('licenceExpiry') or None
    user_id = request.current_user.get('userId')

    if not farm_name:
        return jsonify({'success': False, 'message': 'Farm name is required.'}), 400

    try:
        farm_id = execute_query("""
            INSERT INTO FARM_T (FARM_NAME, FARM_TYPE, ADDRESS, TOTAL_AREA_ACRE, LICENCE_NUMBER, LICENCE_EXPIRY, USER_ID, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1, NOW())
        """, (farm_name, farm_type, location, area_acres, licence_no, licence_expiry, user_id))
        return jsonify({'success': True, 'message': 'Farm created successfully.', 'farmId': farm_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/<int:farm_id>', methods=['PUT'])
@token_required
def update_farm(farm_id):
    """Update existing farm."""
    data = request.get_json() or {}
    farm_name = data.get('farmName', '').strip()
    farm_type = data.get('farmType', 'MIXED').strip()
    location = data.get('location', '').strip()
    area_acres = data.get('areaAcres', 0)
    licence_no = data.get('licenceNumber', '').strip()
    licence_expiry = data.get('licenceExpiry') or None
    user_id = request.current_user.get('userId')
    is_admin = (request.current_user.get('roleName') == 'SUPER_ADMIN')  # SECURITY FIX: was checking roleId == 2, which is FARMER, not admin

    try:
        # Check ownership unless super admin
        if not is_admin:
            existing = execute_query("SELECT FARM_ID FROM FARM_T WHERE FARM_ID = %s AND USER_ID = %s", (farm_id, user_id), fetchone=True)
            if not existing:
                return jsonify({'success': False, 'message': 'Farm not found or access denied.'}), 403

        execute_query("""
            UPDATE FARM_T 
            SET FARM_NAME = %s, FARM_TYPE = %s, ADDRESS = %s, TOTAL_AREA_ACRE = %s, LICENCE_NUMBER = %s, LICENCE_EXPIRY = %s, UPDATED_ON = NOW()
            WHERE FARM_ID = %s
        """, (farm_name, farm_type, location, area_acres, licence_no, licence_expiry, farm_id))
        return jsonify({'success': True, 'message': 'Farm updated successfully.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/<int:farm_id>', methods=['DELETE'])
@token_required
def delete_farm(farm_id):
    """Delete a farm."""
    user_id = request.current_user.get('userId')
    is_admin = (request.current_user.get('roleName') == 'SUPER_ADMIN')  # SECURITY FIX: was checking roleId == 2, which is FARMER, not admin

    try:
        if not is_admin:
            existing = execute_query("SELECT FARM_ID FROM FARM_T WHERE FARM_ID = %s AND USER_ID = %s", (farm_id, user_id), fetchone=True)
            if not existing:
                return jsonify({'success': False, 'message': 'Farm not found or access denied.'}), 403

        execute_query("DELETE FROM FARM_T WHERE FARM_ID = %s", (farm_id,))
        return jsonify({'success': True, 'message': 'Farm deleted successfully.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ─── PONDS ENDPOINTS ───

@farms_bp.route('/ponds', methods=['GET'])
@token_required
def get_all_ponds():
    """Get all ponds scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')  # SECURITY FIX: was checking roleId == 2, which is FARMER, not admin — every farmer saw everyone's data

    try:
        if is_admin:
            ponds = execute_query("""
                SELECT 
                    p.POND_ID, 
                    p.POND_NAME, 
                    p.FARM_ID,
                    f.FARM_NAME,
                    p.AREA_ACRE, 
                    p.DEPTH_METERS, 
                    p.WATER_SOURCE, 
                    p.POND_TYPE,
                    p.CURRENT_FISH_COUNT,
                    p.ENABLED
                FROM POND_T p
                LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                ORDER BY p.POND_ID DESC
            """, fetchall=True)
        else:
            ponds = execute_query("""
                SELECT 
                    p.POND_ID, 
                    p.POND_NAME, 
                    p.FARM_ID,
                    f.FARM_NAME,
                    p.AREA_ACRE, 
                    p.DEPTH_METERS, 
                    p.WATER_SOURCE, 
                    p.POND_TYPE,
                    p.CURRENT_FISH_COUNT,
                    p.ENABLED
                FROM POND_T p
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY p.POND_ID DESC
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'ponds': ponds}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/<int:farm_id>/ponds', methods=['GET'])
@token_required
def get_farm_ponds(farm_id):
    """Get ponds assigned to a specific farm."""
    try:
        ponds = execute_query("""
            SELECT 
                p.POND_ID, 
                p.POND_NAME, 
                p.AREA_ACRE, 
                p.DEPTH_METERS, 
                p.WATER_SOURCE, 
                p.POND_TYPE,
                p.CURRENT_FISH_COUNT,
                p.ENABLED
            FROM POND_T p
            WHERE p.FARM_ID = %s
            ORDER BY p.POND_ID DESC
        """, (farm_id,), fetchall=True)
        return jsonify({'success': True, 'ponds': ponds}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/ponds', methods=['POST'])
@token_required
def create_pond():
    """Add a new pond."""
    data = request.get_json() or {}
    farm_id = data.get('farmId')
    pond_name = data.get('pondName', '').strip()
    area_acre = data.get('areaAcre', 1.0)
    depth_meters = data.get('depthMeters', 1.5)
    water_source = data.get('waterSource', 'BOREHOLE')
    pond_type = data.get('pondType', 'PRIVATE')

    if not farm_id or not pond_name:
        return jsonify({'success': False, 'message': 'Farm ID and Pond Name are required.'}), 400

    try:
        pond_id = execute_query("""
            INSERT INTO POND_T (FARM_ID, POND_NAME, AREA_ACRE, DEPTH_METERS, WATER_SOURCE, POND_TYPE, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, 1, NOW())
        """, (farm_id, pond_name, area_acre, depth_meters, water_source, pond_type))
        return jsonify({'success': True, 'message': 'Pond created successfully.', 'pondId': pond_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/ponds/<int:pond_id>', methods=['PUT'])
@token_required
def update_pond(pond_id):
    """Update an existing pond."""
    data = request.get_json() or {}
    pond_name = data.get('pondName', '').strip()
    area_acre = data.get('areaAcre', 1.0)
    depth_meters = data.get('depthMeters', 1.5)
    water_source = data.get('waterSource', 'BOREHOLE')
    pond_type = data.get('pondType', 'PRIVATE')

    try:
        execute_query("""
            UPDATE POND_T 
            SET POND_NAME = %s, AREA_ACRE = %s, DEPTH_METERS = %s, WATER_SOURCE = %s, POND_TYPE = %s
            WHERE POND_ID = %s
        """, (pond_name, area_acre, depth_meters, water_source, pond_type, pond_id))
        return jsonify({'success': True, 'message': 'Pond updated successfully.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/ponds/<int:pond_id>', methods=['DELETE'])
@token_required
def delete_pond(pond_id):
    """Delete a pond along with its associated devices, batches, and operational logs."""
    user = request.current_user
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    # SECURITY FIX (IDOR): this had no ownership check at all — any logged-in
    # user of any role could delete any pond by ID, including ponds belonging
    # to a completely different farmer. Now verifies the pond's farm belongs
    # to the requesting user, unless they're SUPER_ADMIN.
    if not is_admin:
        owned = execute_query("""
            SELECT p.POND_ID FROM POND_T p JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE p.POND_ID = %s AND f.USER_ID = %s
        """, (pond_id, user.get('userId')), fetchone=True)
        if not owned:
            return jsonify({'success': False, 'message': 'Pond not found or you do not have permission to delete it.'}), 403

    try:
        # 1. Delete associated IoT devices and their sensor probes
        devices = execute_query("SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID = %s", (pond_id,), fetchall=True) or []
        for dev in devices:
            dev_id = dev.get('DEVICE_ID')
            if dev_id:
                try:
                    execute_query("DELETE FROM SENSOR_ALERT_T WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)", (dev_id,))
                except Exception: pass
                # NOTE: removed dead deletes against SENSOR_READINGS_HIST_T /
                # WATER_SAMPLING_T / FEEDING_LOG_T / HARVEST_LOG_T /
                # TREATMENT_LOG_T below — none of those tables exist in
                # fish_farm_schema.sql, so they always silently no-op'd via
                # the try/except. Replaced with the real telemetry tables.
                try:
                    execute_query("DELETE FROM SENSOR_REALTIME_T WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)", (dev_id,))
                except Exception: pass
                try:
                    execute_query("DELETE FROM SENSOR_ARCHIVE_T WHERE SENSOR_ID IN (SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID = %s)", (dev_id,))
                except Exception: pass
                try:
                    execute_query("DELETE FROM SENSOR_REF_T WHERE DEVICE_ID = %s", (dev_id,))
                except Exception: pass
                try:
                    execute_query("DELETE FROM DEVICE_T WHERE DEVICE_ID = %s", (dev_id,))
                except Exception: pass

        # 2. Delete fish stock batches in this pond
        try:
            execute_query("DELETE FROM BATCH_T WHERE POND_ID = %s", (pond_id,))
        except Exception: pass

        # 4. Delete the pond row from POND_T
        execute_query("DELETE FROM POND_T WHERE POND_ID = %s", (pond_id,))
        return jsonify({'success': True, 'message': 'Pond deleted successfully.'}), 200
    except Exception as e:
        print(f"Error deleting pond: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
