from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

fish_bp = Blueprint('fish', __name__)

@fish_bp.route('/species', methods=['GET'])
@token_required
def get_species():
    """List fish species catalog."""
    try:
        species = execute_query("""
            SELECT SPECIES_ID, COMMON_NAME, SCIENTIFIC_NAME, OPTIMAL_PH_MIN, OPTIMAL_PH_MAX, OPTIMAL_TEMP_MIN, OPTIMAL_TEMP_MAX
            FROM SPECIES_REF_T
        """, fetchall=True)
        return jsonify({'success': True, 'species': species}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/batches', methods=['GET'])
@token_required
def get_fish_batches():
    """List active fish stocking batches across ponds."""
    try:
        batches = execute_query("""
            SELECT 
                b.BATCH_ID,
                b.POND_ID,
                p.POND_NAME,
                s.COMMON_NAME as SPECIES_NAME,
                b.INITIAL_QUANTITY,
                b.CURRENT_QUANTITY,
                b.AVERAGE_WEIGHT_GRAMS,
                b.STOCKING_DATE,
                b.HARVEST_EXPECTED_DATE
            FROM FISH_BATCH_T b
            LEFT JOIN POND_T p ON b.POND_ID = p.POND_ID
            LEFT JOIN SPECIES_REF_T s ON b.SPECIES_ID = s.SPECIES_ID
            ORDER BY b.BATCH_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'batches': batches}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@fish_bp.route('/feeding', methods=['GET'])
@token_required
def get_feeding_logs():
    """Get fish feeding records."""
    try:
        logs = execute_query("""
            SELECT 
                f.LOG_ID,
                p.POND_NAME,
                f.FEED_TYPE,
                f.QUANTITY_KG,
                f.FEEDING_TIME,
                f.REMARKS
            FROM FEEDING_LOG_T f
            LEFT JOIN POND_T p ON f.POND_ID = p.POND_ID
            ORDER BY f.FEEDING_TIME DESC LIMIT 50
        """, fetchall=True)
        return jsonify({'success': True, 'feedingLogs': logs}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
