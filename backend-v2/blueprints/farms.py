from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, build_farm_filter

farms_bp = Blueprint('farms', __name__)

def serialize_dt(val):
    if val is None: return None
    if hasattr(val, 'isoformat'): return val.isoformat()
    return str(val)

@farms_bp.route('/api/farms/', methods=['GET'])
@token_required
def get_farms(current_user):
    """List farms with owner DISPLAY_NAME. Tenant isolated."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        query = f"""
            SELECT f.*, u.DISPLAY_NAME AS OWNER_NAME
            FROM FARM_T f
            JOIN USER_T u ON f.USER_ID = u.USER_ID
            WHERE f.ENABLED = 1 {farm_filter}
        """
        farms = execute_query(query, params)
        for farm in farms:
            farm['CREATED_ON'] = serialize_dt(farm.get('CREATED_ON'))
            farm['UPDATED_ON'] = serialize_dt(farm.get('UPDATED_ON'))
            farm['LICENCE_EXPIRY'] = serialize_dt(farm.get('LICENCE_EXPIRY'))
            
        return jsonify({'success': True, 'data': farms}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/api/farms/', methods=['POST'])
@token_required
@role_required('FARMER', 'ADMIN', 'SUPER_ADMIN')
def create_farm(current_user):
    """Create a new farm. Sets USER_ID from JWT."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
            
        farm_name = data.get('FARM_NAME')
        if not farm_name:
            return jsonify({'success': False, 'message': 'FARM_NAME is required'}), 400
            
        query = """
            INSERT INTO FARM_T (
                USER_ID, FARM_NAME, FARM_TYPE, ADDRESS, LATITUDE, LONGITUDE,
                TOTAL_AREA_ACRE, LICENCE_NUMBER, LICENCE_EXPIRY, NOTES, CREATED_ON, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s)
        """
        params = (
            current_user['user_id'],
            farm_name,
            data.get('FARM_TYPE'),
            data.get('ADDRESS'),
            data.get('LATITUDE'),
            data.get('LONGITUDE'),
            data.get('TOTAL_AREA_ACRE'),
            data.get('LICENCE_NUMBER'),
            data.get('LICENCE_EXPIRY'),
            data.get('NOTES'),
            current_user['user_id']
        )
        
        execute_query(query, params)
        return jsonify({'success': True, 'message': 'Farm created successfully'}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/api/farms/<int:farm_id>', methods=['GET'])
@token_required
def get_farm(current_user, farm_id):
    """Get single farm details."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        query = f"""
            SELECT f.*, u.DISPLAY_NAME AS OWNER_NAME
            FROM FARM_T f
            JOIN USER_T u ON f.USER_ID = u.USER_ID
            WHERE f.FARM_ID = %s AND f.ENABLED = 1 {farm_filter}
        """
        final_params = (farm_id,) + tuple(params)
        farms = execute_query(query, final_params)
        
        if not farms:
            return jsonify({'success': False, 'message': 'Farm not found'}), 404
            
        farm = farms[0]
        farm['CREATED_ON'] = serialize_dt(farm.get('CREATED_ON'))
        farm['UPDATED_ON'] = serialize_dt(farm.get('UPDATED_ON'))
        farm['LICENCE_EXPIRY'] = serialize_dt(farm.get('LICENCE_EXPIRY'))
            
        return jsonify({'success': True, 'data': farm}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/api/farms/<int:farm_id>', methods=['PUT'])
@token_required
def update_farm(current_user, farm_id):
    """Update farm details."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
            
        # First verify access
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        check_query = f"SELECT FARM_ID FROM FARM_T f WHERE f.FARM_ID = %s {farm_filter}"
        if not execute_query(check_query, (farm_id,) + tuple(params)):
            return jsonify({'success': False, 'message': 'Farm not found or access denied'}), 404
            
        update_fields = []
        update_params = []
        
        fields = ['FARM_NAME', 'FARM_TYPE', 'ADDRESS', 'LATITUDE', 'LONGITUDE', 
                  'TOTAL_AREA_ACRE', 'LICENCE_NUMBER', 'LICENCE_EXPIRY', 'NOTES', 'ENABLED']
                  
        for field in fields:
            if field in data:
                update_fields.append(f"{field} = %s")
                update_params.append(data[field])
                
        if not update_fields:
            return jsonify({'success': False, 'message': 'No valid fields provided for update'}), 400
            
        update_fields.append("UPDATED_ON = NOW()")
        update_fields.append("UPDATED_BY = %s")
        update_params.append(current_user['user_id'])
        
        update_params.append(farm_id)
        
        query = f"UPDATE FARM_T SET {', '.join(update_fields)} WHERE FARM_ID = %s"
        execute_query(query, tuple(update_params))
        
        return jsonify({'success': True, 'message': 'Farm updated successfully'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/api/farms/<int:farm_id>/ponds', methods=['GET'])
@token_required
def get_farm_ponds(current_user, farm_id):
    """List ponds for a farm."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        check_query = f"SELECT FARM_ID FROM FARM_T f WHERE f.FARM_ID = %s {farm_filter}"
        if not execute_query(check_query, (farm_id,) + tuple(params)):
            return jsonify({'success': False, 'message': 'Farm not found or access denied'}), 404
            
        query = "SELECT * FROM POND_T WHERE FARM_ID = %s AND ENABLED = 1"
        ponds = execute_query(query, (farm_id,))
        
        for pond in ponds:
            pond['CREATED_ON'] = serialize_dt(pond.get('CREATED_ON'))
            
        return jsonify({'success': True, 'data': ponds}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/api/farms/<int:farm_id>/ponds', methods=['POST'])
@token_required
def create_farm_pond(current_user, farm_id):
    """Create a pond under a farm."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        check_query = f"SELECT FARM_ID FROM FARM_T f WHERE f.FARM_ID = %s {farm_filter}"
        if not execute_query(check_query, (farm_id,) + tuple(params)):
            return jsonify({'success': False, 'message': 'Farm not found or access denied'}), 404
            
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
            
        pond_name = data.get('POND_NAME')
        if not pond_name:
            return jsonify({'success': False, 'message': 'POND_NAME is required'}), 400
            
        query = """
            INSERT INTO POND_T (
                FARM_ID, POND_NAME, ADDRESS, LATITUDE, LONGITUDE, 
                AREA_ACRE, DEPTH_METERS, WATER_SOURCE, POND_TYPE, 
                OWNERSHIP_TYPE, CURRENT_FISH_COUNT, NOTES, CREATED_ON, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s)
        """
        
        pond_params = (
            farm_id,
            pond_name,
            data.get('ADDRESS'),
            data.get('LATITUDE'),
            data.get('LONGITUDE'),
            data.get('AREA_ACRE'),
            data.get('DEPTH_METERS'),
            data.get('WATER_SOURCE'),
            data.get('POND_TYPE', 'PRIVATE'),
            data.get('OWNERSHIP_TYPE'),
            data.get('CURRENT_FISH_COUNT', 0),
            data.get('NOTES'),
            current_user['user_id']
        )
        
        execute_query(query, pond_params)
        
        return jsonify({'success': True, 'message': 'Pond created successfully'}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
