from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required, role_required

fish_bp = Blueprint('fish', __name__)

@fish_bp.route('/species', methods=['GET'])
@token_required
def get_species():
    """List fish species catalog from FISH_SPECIES_T."""
    try:
        species = execute_query("""
            SELECT 
                SPECIES_ID, 
                COMMON_NAME, 
                SCIENTIFIC_NAME, 
                AVG_TIME_TO_HALF_KG, 
                AVG_TIME_TO_ONE_KG, 
                AVG_DAYS_TO_MARKET, 
                OPTIMAL_TEMP_MIN, 
                OPTIMAL_TEMP_MAX, 
                OPTIMAL_PH_MIN, 
                OPTIMAL_PH_MAX, 
                OPTIMAL_DO_MIN,
                ENABLED
            FROM FISH_SPECIES_T
            ORDER BY SPECIES_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'species': species or []}), 200
    except Exception as e:
        print(f"Error fetching species: {e}")
        return jsonify({'success': True, 'species': []}), 200

@fish_bp.route('/species', methods=['POST'])
@token_required
@role_required('SUPER_ADMIN')
def create_species():
    """Add a new species to FISH_SPECIES_T.
    SECURITY FIX (Round 2): this had no role restriction at all — any
    freshly signed-up user could modify shared reference data (optimal
    temperature/pH ranges, species names) that every farm's fish records
    depend on. Restricted to SUPER_ADMIN."""
    data = request.get_json() or {}
    common_name = data.get('commonName', '').strip()
    scientific_name = data.get('scientificName', '').strip()
    half_kg_days = data.get('halfKgDays')
    one_kg_days = data.get('oneKgDays')
    market_days = data.get('marketDays')
    temp_min = data.get('tempMin')
    temp_max = data.get('tempMax')
    ph_min = data.get('phMin')
    ph_max = data.get('phMax')
    do_min = data.get('doMin')

    if not common_name:
        return jsonify({'success': False, 'message': 'Common name is required.'}), 400

    try:
        species_id = execute_query("""
            INSERT INTO FISH_SPECIES_T (
                COMMON_NAME, SCIENTIFIC_NAME, AVG_TIME_TO_HALF_KG, AVG_TIME_TO_ONE_KG, AVG_DAYS_TO_MARKET,
                OPTIMAL_TEMP_MIN, OPTIMAL_TEMP_MAX, OPTIMAL_PH_MIN, OPTIMAL_PH_MAX, OPTIMAL_DO_MIN, ENABLED, CREATED_ON
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, NOW())
        """, (common_name, scientific_name or None, half_kg_days, one_kg_days, market_days, temp_min, temp_max, ph_min, ph_max, do_min))
        return jsonify({'success': True, 'message': 'Species added.', 'speciesId': species_id}), 201
    except Exception as e:
        print(f"Error creating species: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/species/<int:species_id>', methods=['PUT'])
@token_required
@role_required('SUPER_ADMIN')
def update_species(species_id):
    """Update fish species details.
    SECURITY FIX (Round 2): no role restriction — restricted to SUPER_ADMIN,
    same reasoning as create_species above."""
    data = request.get_json() or {}
    common_name = data.get('commonName', '').strip()
    scientific_name = data.get('scientificName', '').strip()
    half_kg_days = data.get('halfKgDays')
    one_kg_days = data.get('oneKgDays')
    market_days = data.get('marketDays')
    temp_min = data.get('tempMin')
    temp_max = data.get('tempMax')
    ph_min = data.get('phMin')
    ph_max = data.get('phMax')
    do_min = data.get('doMin')

    try:
        execute_query("""
            UPDATE FISH_SPECIES_T 
            SET COMMON_NAME = %s, SCIENTIFIC_NAME = %s, AVG_TIME_TO_HALF_KG = %s, AVG_TIME_TO_ONE_KG = %s, AVG_DAYS_TO_MARKET = %s,
                OPTIMAL_TEMP_MIN = %s, OPTIMAL_TEMP_MAX = %s, OPTIMAL_PH_MIN = %s, OPTIMAL_PH_MAX = %s, OPTIMAL_DO_MIN = %s, UPDATED_ON = NOW()
            WHERE SPECIES_ID = %s
        """, (common_name, scientific_name or None, half_kg_days, one_kg_days, market_days, temp_min, temp_max, ph_min, ph_max, do_min, species_id))
        return jsonify({'success': True, 'message': 'Species updated.'}), 200
    except Exception as e:
        print(f"Error updating species: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/species/<int:species_id>', methods=['DELETE'])
@token_required
@role_required('SUPER_ADMIN')
def delete_species(species_id):
    """Delete or soft-delete a species from FISH_SPECIES_T.
    SECURITY FIX (Round 2): no role restriction — restricted to SUPER_ADMIN,
    same reasoning as create_species above."""
    try:
        # Check if species is linked to any batches in BATCH_T
        batch_check = execute_query(
            "SELECT COUNT(*) as count FROM BATCH_T WHERE SPECIES_ID = %s", 
            (species_id,), 
            fetchone=True
        )
        has_batches = batch_check and batch_check.get('count', 0) > 0

        if has_batches:
            # Soft delete — disable species to preserve historical batch integrity
            execute_query("UPDATE FISH_SPECIES_T SET ENABLED = 0 WHERE SPECIES_ID = %s", (species_id,))
            return jsonify({
                'success': True, 
                'message': 'Species deactivated (Soft Deleted) to preserve linked batch history.'
            }), 200
        else:
            # Hard delete if no dependent data exists
            execute_query("DELETE FROM FISH_SPECIES_T WHERE SPECIES_ID = %s", (species_id,))
            return jsonify({'success': True, 'message': 'Species deleted successfully.'}), 200
    except Exception as e:
        print(f"Error deleting species: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/batches', methods=['GET'])
@token_required
def get_fish_batches():
    """List active fish stocking batches, scoped by user role.
    SECURITY FIX (Round 2): had zero ownership checks — any user could view
    every farm's fish stock batches. Same scoping pattern used elsewhere
    (POND_T -> FARM_T.USER_ID), with SUPER_ADMIN seeing everything."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    try:
        if is_admin:
            batches = execute_query("""
                SELECT 
                    b.BATCH_ID,
                    b.POND_ID,
                    p.POND_NAME,
                    s.COMMON_NAME as SPECIES_NAME,
                    b.QUANTITY as INITIAL_QUANTITY,
                    b.QUANTITY as CURRENT_QUANTITY,
                    COALESCE(DATE_FORMAT(b.BATCH_DATE, '%%Y-%%m-%%d'), DATE_FORMAT(b.CREATED_ON, '%%Y-%%m-%%d'), '—') as STOCKING_DATE
                FROM BATCH_T b
                LEFT JOIN POND_T p ON b.POND_ID = p.POND_ID
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                ORDER BY b.BATCH_ID DESC
            """, fetchall=True)
        else:
            batches = execute_query("""
                SELECT 
                    b.BATCH_ID,
                    b.POND_ID,
                    p.POND_NAME,
                    s.COMMON_NAME as SPECIES_NAME,
                    b.QUANTITY as INITIAL_QUANTITY,
                    b.QUANTITY as CURRENT_QUANTITY,
                    COALESCE(DATE_FORMAT(b.BATCH_DATE, '%%Y-%%m-%%d'), DATE_FORMAT(b.CREATED_ON, '%%Y-%%m-%%d'), '—') as STOCKING_DATE
                FROM BATCH_T b
                JOIN POND_T p ON b.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                WHERE f.USER_ID = %s
                ORDER BY b.BATCH_ID DESC
            """, (user_id,), fetchall=True)
        return jsonify({'success': True, 'batches': batches or []}), 200
    except Exception as e:
        print(f"Error fetching batches: {e}")
        return jsonify({'success': True, 'batches': []}), 200

@fish_bp.route('/batches', methods=['POST'])
@token_required
def create_batch():
    """
    Add a new fish stocking batch to BATCH_T.
    SECURITY FIX (Round 2): had zero ownership check — any user could add a
    batch to any pond, including one they don't own. Now verifies the pond
    belongs to the requester, unless they're SUPER_ADMIN.
    """
    data = request.get_json() or {}
    species_id = data.get('speciesId')
    pond_id = data.get('pondId')
    initial_qty = data.get('initialQuantity', 0)
    stocking_date = data.get('stockingDate')
    user = request.current_user
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    if not pond_id or not species_id:
        return jsonify({'success': False, 'message': 'Pond ID and Species ID are required.'}), 400

    if not is_admin:
        owned = execute_query("""
            SELECT p.POND_ID FROM POND_T p JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE p.POND_ID = %s AND f.USER_ID = %s
        """, (pond_id, user.get('userId')), fetchone=True)
        if not owned:
            return jsonify({'success': False, 'message': 'Pond not found or access denied.'}), 403

    try:
        batch_id = execute_query("""
            INSERT INTO BATCH_T (POND_ID, SPECIES_ID, QUANTITY, BATCH_DATE, BATCH_STATUS, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, COALESCE(%s, CURDATE()), 'OPEN', 1, NOW())
        """, (pond_id, species_id, initial_qty, stocking_date or None))
        return jsonify({'success': True, 'message': 'Fish batch created.', 'batchId': batch_id}), 201
    except Exception as e:
        print(f"Error creating batch: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/batches/<int:batch_id>', methods=['PUT'])
@token_required
def update_batch(batch_id):
    """
    Update an existing fish stocking batch in BATCH_T.
    SECURITY FIX (Round 2): had zero ownership check — any user could edit
    any other farm's fish stock batch by ID.
    """
    data = request.get_json() or {}
    initial_qty = data.get('initialQuantity')
    stocking_date = data.get('stockingDate')
    user = request.current_user
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    if not is_admin:
        owned = execute_query("""
            SELECT b.BATCH_ID FROM BATCH_T b
            JOIN POND_T p ON b.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE b.BATCH_ID = %s AND f.USER_ID = %s
        """, (batch_id, user.get('userId')), fetchone=True)
        if not owned:
            return jsonify({'success': False, 'message': 'Batch not found or access denied.'}), 403

    try:
        execute_query("""
            UPDATE BATCH_T 
            SET QUANTITY = COALESCE(%s, QUANTITY),
                BATCH_DATE = COALESCE(%s, BATCH_DATE)
            WHERE BATCH_ID = %s
        """, (initial_qty, stocking_date or None, batch_id))
        return jsonify({'success': True, 'message': 'Batch updated.'}), 200
    except Exception as e:
        print(f"Error updating batch: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/batches/<int:batch_id>', methods=['DELETE'])
@token_required
def delete_batch(batch_id):
    """
    Delete a fish stocking batch from BATCH_T.
    Called when user clicks Delete on a fish batch row.
    SECURITY FIX (Round 2): had zero ownership check — any user could
    delete any other farm's fish stock batch by ID.
    """
    user = request.current_user
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')

    if not is_admin:
        owned = execute_query("""
            SELECT b.BATCH_ID FROM BATCH_T b
            JOIN POND_T p ON b.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE b.BATCH_ID = %s AND f.USER_ID = %s
        """, (batch_id, user.get('userId')), fetchone=True)
        if not owned:
            return jsonify({'success': False, 'message': 'Batch not found or access denied.'}), 403

    try:
        execute_query("DELETE FROM BATCH_T WHERE BATCH_ID = %s", (batch_id,))
        return jsonify({'success': True, 'message': 'Batch deleted.'}), 200
    except Exception as e:
        print(f"Error deleting batch: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/feeding', methods=['GET'])
@token_required
def get_feeding_logs():
    """Get fish feeding records."""
    try:
        logs = execute_query("""
            SELECT 
                f.SCHEDULE_ID as LOG_ID,
                p.POND_NAME,
                f.FEED_TYPE,
                f.QUANTITY_PER_FEED_KG as QUANTITY_KG,
                f.FEEDING_TIME,
                f.NOTES as REMARKS
            FROM FEEDING_SCHEDULE_T f
            LEFT JOIN POND_T p ON f.POND_ID = p.POND_ID
            ORDER BY f.SCHEDULE_ID DESC LIMIT 50
        """, fetchall=True)
        return jsonify({'success': True, 'feedingLogs': logs or []}), 200
    except Exception as e:
        print(f"Error fetching feeding logs: {e}")
        return jsonify({'success': True, 'feedingLogs': []}), 200
