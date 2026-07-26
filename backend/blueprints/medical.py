from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

medical_bp = Blueprint('medical', __name__)

@medical_bp.route('/health-logs', methods=['GET'])
@token_required
def get_health_logs():
    """List fish medical health observations and treatments."""
    try:
        logs = execute_query("""
            SELECT 
                m.LOG_ID,
                p.POND_NAME,
                m.DISEASE_NAME,
                m.SYMPTOMS,
                m.TREATMENT_APPLIED,
                m.MORTALITY_COUNT,
                m.LOGGED_DATE,
                m.STATUS
            FROM FISH_HEALTH_LOG_T m
            LEFT JOIN POND_T p ON m.POND_ID = p.POND_ID
            ORDER BY m.LOGGED_DATE DESC
        """, fetchall=True)
        return jsonify({'success': True, 'healthLogs': logs}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@medical_bp.route('/health-logs', methods=['POST'])
@token_required
def add_health_log():
    """Record a fish medical treatment or health log."""
    data = request.get_json() or {}
    pond_id = data.get('pondId')
    disease_name = data.get('diseaseName', '').strip()
    symptoms = data.get('symptoms', '').strip()
    treatment = data.get('treatment', '').strip()
    mortality = data.get('mortalityCount', 0)

    if not pond_id or not disease_name:
        return jsonify({'success': False, 'message': 'Pond ID and Disease Name required.'}), 400

    try:
        log_id = execute_query("""
            INSERT INTO FISH_HEALTH_LOG_T (POND_ID, DISEASE_NAME, SYMPTOMS, TREATMENT_APPLIED, MORTALITY_COUNT, LOGGED_DATE, STATUS)
            VALUES (%s, %s, %s, %s, %s, NOW(), 'UNDER_TREATMENT')
        """, (pond_id, disease_name, symptoms, treatment, mortality))
        return jsonify({'success': True, 'message': 'Health log recorded.', 'logId': log_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
