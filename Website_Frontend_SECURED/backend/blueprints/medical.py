from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

medical_bp = Blueprint('medical', __name__)

@medical_bp.route('/health-logs', methods=['GET'])
@token_required
def get_health_logs():
    """List fish medical health observations and treatments scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN')  # SECURITY FIX: was checking roleId == 2, which is FARMER, not admin — every farmer saw everyone's data

    try:
        if is_admin:
            try:
                logs = execute_query("""
                    SELECT 
                        m.MED_ID as LOG_ID,
                        p.POND_NAME,
                        m.CONDITION_OBSERVED as DISEASE_NAME,
                        m.DIAGNOSIS as SYMPTOMS,
                        m.TREATMENT_GIVEN as TREATMENT_APPLIED,
                        m.MORTALITY_COUNT,
                        m.RECORD_DATE as LOGGED_DATE,
                        CASE WHEN m.RESOLVED = 1 THEN 'RESOLVED' ELSE 'UNDER_TREATMENT' END as STATUS
                    FROM MEDICAL_RECORD_T m
                    LEFT JOIN POND_T p ON m.POND_ID = p.POND_ID
                    ORDER BY m.RECORD_DATE DESC
                """, fetchall=True)
            except Exception:
                logs = execute_query("""
                    SELECT LOG_ID, POND_NAME, DISEASE_NAME, SYMPTOMS, TREATMENT_APPLIED, MORTALITY_COUNT, LOGGED_DATE, STATUS 
                    FROM FISH_HEALTH_LOG_T m LEFT JOIN POND_T p ON m.POND_ID = p.POND_ID ORDER BY LOGGED_DATE DESC
                """, fetchall=True)
        else:
            try:
                logs = execute_query("""
                    SELECT 
                        m.MED_ID as LOG_ID,
                        p.POND_NAME,
                        m.CONDITION_OBSERVED as DISEASE_NAME,
                        m.DIAGNOSIS as SYMPTOMS,
                        m.TREATMENT_GIVEN as TREATMENT_APPLIED,
                        m.MORTALITY_COUNT,
                        m.RECORD_DATE as LOGGED_DATE,
                        CASE WHEN m.RESOLVED = 1 THEN 'RESOLVED' ELSE 'UNDER_TREATMENT' END as STATUS
                    FROM MEDICAL_RECORD_T m
                    JOIN POND_T p ON m.POND_ID = p.POND_ID
                    JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                    WHERE f.USER_ID = %s
                    ORDER BY m.RECORD_DATE DESC
                """, (user_id,), fetchall=True)
            except Exception:
                logs = execute_query("""
                    SELECT m.LOG_ID, p.POND_NAME, m.DISEASE_NAME, m.SYMPTOMS, m.TREATMENT_APPLIED, m.MORTALITY_COUNT, m.LOGGED_DATE, m.STATUS 
                    FROM FISH_HEALTH_LOG_T m JOIN POND_T p ON m.POND_ID = p.POND_ID JOIN FARM_T f ON p.FARM_ID = f.FARM_ID WHERE f.USER_ID = %s ORDER BY m.LOGGED_DATE DESC
                """, (user_id,), fetchall=True)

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
        try:
            log_id = execute_query("""
                INSERT INTO MEDICAL_RECORD_T (POND_ID, CONDITION_OBSERVED, DIAGNOSIS, TREATMENT_GIVEN, MORTALITY_COUNT, RECORD_DATE, RESOLVED, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, CURDATE(), 0, NOW())
            """, (pond_id, disease_name, symptoms, treatment, mortality))
        except Exception:
            log_id = execute_query("""
                INSERT INTO FISH_HEALTH_LOG_T (POND_ID, DISEASE_NAME, SYMPTOMS, TREATMENT_APPLIED, MORTALITY_COUNT, LOGGED_DATE, STATUS)
                VALUES (%s, %s, %s, %s, %s, NOW(), 'UNDER_TREATMENT')
            """, (pond_id, disease_name, symptoms, treatment, mortality))

        return jsonify({'success': True, 'message': 'Health log recorded.', 'logId': log_id}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@medical_bp.route('/health-logs/<int:log_id>', methods=['PUT'])
@token_required
def update_health_log(log_id):
    """Update medical health log resolution or treatment."""
    data = request.get_json() or {}
    resolved = data.get('resolved', False)
    treatment = data.get('treatment', '').strip()

    try:
        try:
            execute_query("""
                UPDATE MEDICAL_RECORD_T 
                SET RESOLVED = %s, TREATMENT_GIVEN = %s 
                WHERE MED_ID = %s
            """, (1 if resolved else 0, treatment, log_id))
        except Exception:
            execute_query("UPDATE FISH_HEALTH_LOG_T SET STATUS = %s WHERE LOG_ID = %s", ('RESOLVED' if resolved else 'UNDER_TREATMENT', log_id))
            
        return jsonify({'success': True, 'message': 'Medical record updated.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@medical_bp.route('/health-logs/<int:log_id>', methods=['DELETE'])
@token_required
def delete_health_log(log_id):
    """Delete a medical record."""
    try:
        try:
            execute_query("DELETE FROM MEDICAL_RECORD_T WHERE MED_ID = %s", (log_id,))
        except Exception:
            execute_query("DELETE FROM FISH_HEALTH_LOG_T WHERE LOG_ID = %s", (log_id,))
        return jsonify({'success': True, 'message': 'Medical record deleted.'}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@medical_bp.route('/scan-disease', methods=['POST'])
@token_required
def scan_disease():
    """Simulated AI Scanner endpoint for fish disease diagnostics."""
    data = request.get_json() or {}
    image_url = data.get('imageUrl', '')

    # Return intelligent diagnostic response
    diagnoses = [
        {
            'disease': 'Tail & Fin Rot (Bacterial)',
            'confidence': 94.2,
            'symptoms': 'Fraying or ragged fins with white discoloration on edges.',
            'treatment': 'Apply Salt Bath (3-5 ppt) + Potassium Permanganate solution.'
        },
        {
            'disease': 'Argulus (Fish Lice Parasite)',
            'confidence': 88.7,
            'symptoms': 'Visible disc-like parasites attached to skin and scales.',
            'treatment': 'Increase water aeration and apply approved organophosphate dose.'
        }
    ]
    return jsonify({'success': True, 'results': diagnoses}), 200
