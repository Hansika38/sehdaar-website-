from flask import Blueprint, request, jsonify
from db import execute_query
from security import token_required, role_required, build_farm_filter
from datetime import date, datetime

medical_bp = Blueprint('medical', __name__)

def serialize_datetime(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return obj

@medical_bp.route('/records', methods=['GET'])
@token_required
def get_medical_records(current_user):
    """List medical records from MEDICAL_RECORD_T joined with POND_T and FARM_T."""
    try:
        # Build farm filter for the join
        farm_filter, params = build_farm_filter(current_user, table_prefix='f')
        
        query = f"""
            SELECT m.*, p.POND_NAME, f.FARM_NAME
            FROM MEDICAL_RECORD_T m
            JOIN POND_T p ON m.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            WHERE m.ENABLED = 1 {farm_filter}
            ORDER BY m.RECORD_DATE DESC
        """
        
        records = execute_query(query, params)
        for r in records:
            for k, v in r.items():
                r[k] = serialize_datetime(v)
                
        return jsonify(records), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@medical_bp.route('/records', methods=['POST'])
@token_required
def create_medical_record(current_user):
    """Create new medical record."""
    try:
        data = request.json
        pond_id = data.get('pond_id')
        record_date = data.get('record_date')
        condition = data.get('condition_observed')
        
        if not pond_id or not record_date or not condition:
            return jsonify({'error': 'pond_id, record_date, and condition_observed are required'}), 400
            
        query = """
            INSERT INTO MEDICAL_RECORD_T (
                POND_ID, RECORD_DATE, CONDITION_OBSERVED, DIAGNOSIS, 
                TREATMENT_GIVEN, DRUG_NAME, DOSAGE, TREATED_BY, 
                WITHDRAWAL_PERIOD_END, MORTALITY_COUNT, NOTES, CREATED_BY
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            pond_id, record_date, condition, data.get('diagnosis'),
            data.get('treatment_given'), data.get('drug_name'), data.get('dosage'),
            data.get('treated_by'), data.get('withdrawal_period_end'),
            data.get('mortality_count', 0), data.get('notes'), current_user['login_id']
        )
        
        execute_query(query, params, commit=True)
        return jsonify({'message': 'Medical record created successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@medical_bp.route('/records/<int:med_id>/resolve', methods=['PUT'])
@token_required
def resolve_medical_record(current_user, med_id):
    """Mark medical record as resolved."""
    try:
        query = """
            UPDATE MEDICAL_RECORD_T 
            SET RESOLVED = 1, RESOLUTION_DATE = CURDATE(), 
                UPDATED_BY = %s, UPDATED_ON = NOW()
            WHERE MED_ID = %s
        """
        execute_query(query, (current_user['login_id'], med_id), commit=True)
        return jsonify({'message': 'Medical record resolved successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500
