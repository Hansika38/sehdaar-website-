from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

farms_bp = Blueprint('farms', __name__)

@farms_bp.route('/', methods=['GET'])
@token_required
def get_farms():
    """Get list of farms with details."""
    try:
        farms = execute_query("""
            SELECT 
                f.FARM_ID, 
                f.FARM_NAME, 
                f.LOCATION, 
                f.AREA_ACRES, 
                f.ESTABLISHED_YEAR, 
                f.STATUS, 
                u.DISPLAY_NAME as OWNER_NAME
            FROM FARM_T f
            LEFT JOIN USER_T u ON f.USER_ID = u.USER_ID
            ORDER BY f.FARM_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'farms': farms}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@farms_bp.route('/', methods=['POST'])
@token_required
def create_farm():
    """Add a new farm."""
    data = request.get_json() or {}
    farm_name = data.get('farmName', '').strip()
    location = data.get('location', '').strip()
    area_acres = data.get('areaAcres', 0)
    user_id = request.current_user.get('userId')

    if not farm_name:
        return jsonify({'success': False, 'message': 'Farm name is required.'}), 400

    try:
        farm_id = execute_query("""
            INSERT INTO FARM_T (FARM_NAME, LOCATION, AREA_ACRES, USER_ID, STATUS, CREATED_ON)
            VALUES (%s, %s, %s, %s, 'ACTIVE', NOW())
        """, (farm_name, location, area_acres, user_id))
        return jsonify({'success': True, 'message': 'Farm created successfully.', 'farmId': farm_id}), 201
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
                p.CAPACITY_LITERS, 
                p.WATER_TYPE, 
                p.DEPTH_METERS, 
                p.STATUS,
                ps.SPECIES_NAME
            FROM POND_T p
            LEFT JOIN POND_SPECIES_T ps ON p.POND_ID = ps.POND_ID
            WHERE p.FARM_ID = %s
        """, (farm_id,), fetchall=True)
        return jsonify({'success': True, 'ponds': ponds}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
