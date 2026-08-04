from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, rate_limit, build_farm_filter

fish_bp = Blueprint('fish_bp', __name__, url_prefix='/api/fish')

def serialize_dt(val):
    if val is None: return None
    if hasattr(val, 'isoformat'): return val.isoformat()
    return str(val)

def serialize_decimal(val):
    if val is None: return None
    return float(val)

@fish_bp.route('/species', methods=['GET'])
@token_required
def get_species(current_user):
    """List all fish species from FISH_SPECIES_T. Include growth metrics and optimal ranges."""
    try:
        query = "SELECT * FROM FISH_SPECIES_T"
        results = execute_query(query)
        for row in results:
            for k, v in row.items():
                if hasattr(v, 'isoformat'): row[k] = serialize_dt(v)
                elif isinstance(v, float) or hasattr(v, 'quantize'): row[k] = serialize_decimal(v)
        return jsonify({"status": "success", "data": results}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@fish_bp.route('/species', methods=['POST'])
@token_required
@role_required('ADMIN', 'SUPER_ADMIN')
def add_species(current_user):
    """Add new species."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        query = """
            INSERT INTO FISH_SPECIES_T (
                COMMON_NAME, SCIENTIFIC_NAME, AVG_TIME_TO_HALF_KG, AVG_TIME_TO_ONE_KG,
                AVG_DAYS_TO_MARKET, OPTIMAL_TEMP_MIN, OPTIMAL_TEMP_MAX, OPTIMAL_PH_MIN,
                OPTIMAL_PH_MAX, OPTIMAL_DO_MIN, NOTES, ENABLED, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            data.get('common_name'), data.get('scientific_name'), data.get('avg_time_to_half_kg'),
            data.get('avg_time_to_one_kg'), data.get('avg_days_to_market'), data.get('optimal_temp_min'),
            data.get('optimal_temp_max'), data.get('optimal_ph_min'), data.get('optimal_ph_max'),
            data.get('optimal_do_min'), data.get('notes'), data.get('enabled', 1), current_user['user_id']
        )
        execute_query(query, params, commit=True)
        return jsonify({"status": "success", "message": "Species added successfully"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@fish_bp.route('/batches', methods=['GET'])
@token_required
def get_batches(current_user):
    """List batches from BATCH_T joined with POND_T and FISH_SPECIES_T. Tenant isolated."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT b.*, p.POND_NAME, p.FARM_ID, s.COMMON_NAME, s.SCIENTIFIC_NAME
            FROM BATCH_T b
            JOIN POND_T p ON b.POND_ID = p.POND_ID
            JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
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

@fish_bp.route('/batches', methods=['POST'])
@token_required
def create_batch(current_user):
    """Create new batch."""
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
            
        query = """
            INSERT INTO BATCH_T (
                SPECIES_ID, POND_ID, BATCH_DATE, QUANTITY, BATCH_STATUS, NOTES, ENABLED, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            data.get('species_id'), data.get('pond_id'), data.get('batch_date'),
            data.get('quantity', 0), data.get('batch_status', 'OPEN'), data.get('notes'),
            data.get('enabled', 1), current_user['user_id']
        )
        execute_query(query, params, commit=True)
        return jsonify({"status": "success", "message": "Batch created successfully"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@fish_bp.route('/stock', methods=['GET'])
@token_required
def get_stock(current_user):
    """List fish records from FISH_T joined with POND_T and FISH_SPECIES_T. Tenant isolated."""
    try:
        farm_filter, params = build_farm_filter(current_user, table_prefix='p')
        query = f"""
            SELECT f.*, p.POND_NAME, p.FARM_ID, s.COMMON_NAME, s.SCIENTIFIC_NAME
            FROM FISH_T f
            JOIN POND_T p ON f.POND_ID = p.POND_ID
            JOIN FISH_SPECIES_T s ON f.SPECIES_ID = s.SPECIES_ID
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
