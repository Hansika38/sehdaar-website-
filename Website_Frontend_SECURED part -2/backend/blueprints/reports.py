from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required, get_user_role_context

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/operational-summary', methods=['GET'])
@token_required
def get_operational_summary():
    """Get operational metrics and summary data for reporting."""
    try:
        user_ctx = getattr(request, 'current_user', {}) or {}
        role_cat, user_id, staff_id = get_user_role_context(user_ctx)
        login_id = user_ctx.get('loginId')

        if role_cat == 'SUPER_ADMIN':
            farms = (execute_query("SELECT COUNT(*) as cnt FROM FARM_T", fetchone=True) or {}).get('cnt', 0)
            ponds = (execute_query("SELECT COUNT(*) as cnt FROM POND_T", fetchone=True) or {}).get('cnt', 0)
            total_fish = (execute_query("SELECT COUNT(*) as cnt FROM FISH_T WHERE CURRENT_STATUS = 'ALIVE'", fetchone=True) or {}).get('cnt', 0)
            # BUG FIX: SENSOR_ALERT_T has no STATUS column (see other blueprints
            # for the same recurring mismatch) — this always threw an exception,
            # which returned raw SQL error text (str(e)) straight to the client.
            # Real unacknowledged breach events live in SENSOR_INCIDENT_T.
            alerts = (execute_query("SELECT COUNT(*) as cnt FROM SENSOR_INCIDENT_T WHERE ACKNOWLEDGED = 0", fetchone=True) or {}).get('cnt', 0)
        else:
            farms = (execute_query("SELECT COUNT(*) as cnt FROM FARM_T WHERE USER_ID = %s OR CREATED_BY = %s", (user_id, login_id), fetchone=True) or {}).get('cnt', 0)
            ponds = (execute_query("""
                SELECT COUNT(*) as cnt FROM POND_T p
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s OR f.CREATED_BY = %s
            """, (user_id, login_id), fetchone=True) or {}).get('cnt', 0)
            total_fish = (execute_query("""
                SELECT COUNT(*) as cnt FROM FISH_T b
                JOIN POND_T p ON b.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE b.CURRENT_STATUS = 'ALIVE' AND (f.USER_ID = %s OR f.CREATED_BY = %s)
            """, (user_id, login_id), fetchone=True) or {}).get('cnt', 0)
            # BUG FIX: two problems here — (1) same STATUS column issue as
            # above, and (2) the join path was wrong: SENSOR_AREA_T has no
            # POND_ID column (it describes position within a pond, e.g.
            # "top / 0.5m depth" — not a pond reference itself). The real
            # path to a pond is SENSOR_REF_T.DEVICE_ID -> DEVICE_T.POND_ID.
            alerts = (execute_query("""
                SELECT COUNT(*) as cnt FROM SENSOR_INCIDENT_T i
                JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE i.ACKNOWLEDGED = 0 AND (f.USER_ID = %s OR f.CREATED_BY = %s)
            """, (user_id, login_id), fetchone=True) or {}).get('cnt', 0)

        return jsonify({
            'success': True,
            'report': {
                'totalFarms': farms,
                'totalPonds': ponds,
                'totalFishStock': total_fish,
                'openAlerts': alerts
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@reports_bp.route('/harvest-forecast', methods=['GET'])
@token_required
def get_harvest_forecast():
    """Get harvest yield forecasting details."""
    try:
        user_ctx = getattr(request, 'current_user', {}) or {}
        role_cat, user_id, staff_id = get_user_role_context(user_ctx)
        login_id = user_ctx.get('loginId')

        if role_cat == 'SUPER_ADMIN':
            forecast = execute_query("""
                SELECT 
                    f.FISH_ID,
                    p.POND_NAME,
                    COALESCE(s.COMMON_NAME, 'Tilapia') as SPECIES_NAME,
                    f.DATE_OF_INTRODUCTION,
                    f.CURRENT_STATUS
                FROM FISH_T f
                LEFT JOIN POND_T p ON f.POND_ID = p.POND_ID
                LEFT JOIN FISH_SPECIES_T s ON f.SPECIES_ID = s.SPECIES_ID
                ORDER BY f.FISH_ID DESC
            """, fetchall=True)
        else:
            forecast = execute_query("""
                SELECT 
                    f.FISH_ID,
                    p.POND_NAME,
                    COALESCE(s.COMMON_NAME, 'Tilapia') as SPECIES_NAME,
                    f.DATE_OF_INTRODUCTION,
                    f.CURRENT_STATUS
                FROM FISH_T f
                LEFT JOIN POND_T p ON f.POND_ID = p.POND_ID
                LEFT JOIN FARM_T farm ON p.FARM_ID = farm.FARM_ID
                LEFT JOIN FISH_SPECIES_T s ON f.SPECIES_ID = s.SPECIES_ID
                WHERE farm.USER_ID = %s OR farm.CREATED_BY = %s
                ORDER BY f.FISH_ID DESC
            """, (user_id, login_id), fetchall=True)

        return jsonify({'success': True, 'forecast': forecast or []}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@reports_bp.route('/export/csv', methods=['GET'])
@token_required
def export_csv_report():
    """Export operational report as formatted CSV download."""
    try:
        user_ctx = getattr(request, 'current_user', {}) or {}
        role_cat, user_id, staff_id = get_user_role_context(user_ctx)
        login_id = user_ctx.get('loginId')

        if role_cat == 'SUPER_ADMIN':
            rows = execute_query("SELECT FISH_ID, POND_ID, SPECIES_ID, DATE_OF_INTRODUCTION, CURRENT_STATUS FROM FISH_T", fetchall=True)
        else:
            rows = execute_query("""
                SELECT f.FISH_ID, f.POND_ID, f.SPECIES_ID, f.DATE_OF_INTRODUCTION, f.CURRENT_STATUS 
                FROM FISH_T f
                JOIN POND_T p ON f.POND_ID = p.POND_ID
                JOIN FARM_T farm ON p.FARM_ID = farm.FARM_ID
                WHERE farm.USER_ID = %s OR farm.CREATED_BY = %s
            """, (user_id, login_id), fetchall=True)

        csv_data = "FISH_ID,POND_ID,SPECIES_ID,DATE_OF_INTRODUCTION,CURRENT_STATUS\n"
        for r in (rows or []):
            csv_data += f"{r.get('FISH_ID')},{r.get('POND_ID')},{r.get('SPECIES_ID')},{r.get('DATE_OF_INTRODUCTION')},{r.get('CURRENT_STATUS')}\n"

        return (csv_data, 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="sehdaar_operational_report.csv"'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@reports_bp.route('/export/pdf', methods=['GET'])
@token_required
def export_pdf_report():
    """
    Generate printable PDF audit summary data.
    NOTE (functional gap, not security): this currently returns a hardcoded
    fake base64 stub ('JVBERi0xLjQK...' is just a PDF file-header fragment,
    not a real document) — no actual PDF is generated. Left as-is since
    building real PDF export needs a library decision (e.g. reportlab/
    weasyprint) and report layout, which is a product task, not a security
    fix. Flagging so it isn't mistaken for working.
    """
    try:
        return jsonify({
            'success': True,
            'message': 'PDF Report compiled successfully.',
            'downloadUrl': 'data:application/pdf;base64,JVBERi0xLjQK...',
            'reportTitle': 'SEHDAAR LLP - Fish Farm Monthly Audit & Biomass Report'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

