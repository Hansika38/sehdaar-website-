from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

accounting_bp = Blueprint('accounting', __name__)

# SECURITY FIX / BUG FIX (Round 2): this whole file was fundamentally
# broken, not just insecure:
#
#   - `role = request.current_user.get('role')` — the JWT field is actually
#     `roleName` (see security.py's generate_jwt payloads in app.py), so
#     `role` was always None. The admin-only company-wide P&L branch never
#     ran; every caller silently got the per-user branch instead. That fails
#     toward *more* restrictive, so it wasn't itself a security hole, but the
#     feature never worked correctly for real admins either.
#   - The per-user branch filtered leases with
#     `WHERE l.LESSEE_USER_ID = %s` — POND_LEASE_T has no LESSEE_USER_ID
#     column at all in fish_farm_schema.sql, so this always threw.
#   - It also queried FEEDING_LOG_T (doesn't exist anywhere in the schema),
#     FISH_REPORT_T.HARVEST_WEIGHT_KG, and MEDICAL_RECORD_T.COST_INR — none
#     of which exist either.
#
# There is currently no schema support for feed cost, harvest revenue, or
# treatment cost tracking — adding that needs a schema change and a product
# decision on what to track, which is a bigger conversation than a security
# patch. Rather than invent numbers from columns that don't exist, /summary
# now returns real lease-expense figures (the one cost that genuinely has a
# backing table), properly scoped by ownership — this endpoint had zero
# access control before, so any logged-in user could see every farm's lease
# payments — plus an explicit `dataAvailable` flag so the frontend can show
# "not available yet" instead of a fabricated P&L for the untracked pieces.


@accounting_bp.route('/summary', methods=['GET'])
@token_required
def get_accounting_summary():
    """
    Get a financial summary for the logged-in Farmer, or company-wide for
    Super Admin. Only pond-lease expense has real schema support today;
    feed cost, harvest revenue, and treatment cost are flagged as not yet
    trackable rather than estimated from columns that don't exist.
    """
    user_id = request.current_user.get('userId')
    is_admin = (request.current_user.get('roleName') == 'SUPER_ADMIN')

    try:
        if is_admin:
            result = execute_query("""
                SELECT COALESCE(SUM(l.LEASE_AMOUNT), 0) as TOTAL_LEASE_EXPENSE
                FROM POND_LEASE_T l
                WHERE l.LEASE_STATUS = 'ACTIVE'
            """, fetchone=True) or {}
        else:
            result = execute_query("""
                SELECT COALESCE(SUM(l.LEASE_AMOUNT), 0) as TOTAL_LEASE_EXPENSE
                FROM POND_LEASE_T l
                JOIN POND_T p ON l.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE l.LEASE_STATUS = 'ACTIVE' AND f.USER_ID = %s
            """, (user_id,), fetchone=True) or {}

        lease_exp = float(result.get('TOTAL_LEASE_EXPENSE', 0))

        return jsonify({
            'success': True,
            'summary': {
                'expenses': {
                    'pondLeases': lease_exp,
                    'totalTrackedExpenses': lease_exp
                },
                'dataAvailable': {
                    'pondLeases': True,
                    'feedCost': False,
                    'harvestRevenue': False,
                    'treatmentCost': False
                },
                'note': 'Feed cost, harvest revenue, and treatment cost are not yet tracked in the database schema — only pond lease expense is currently available.'
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@accounting_bp.route('/leases', methods=['GET'])
@token_required
def get_pond_leases():
    """List pond lease payments and agreements, scoped by user role."""
    user_id = request.current_user.get('userId')
    is_admin = (request.current_user.get('roleName') == 'SUPER_ADMIN')

    try:
        # SECURITY FIX (Round 2): this endpoint had zero access control
        # before — any logged-in user saw every farm's lease payments.
        # Also fixed the column names below: POND_LEASE_T has
        # LEASE_START_DATE/LEASE_END_DATE/LEASE_STATUS (not START_DATE/
        # END_DATE/STATUS) and no LESSEE_USER_ID column, so the LESSEE_NAME
        # join is no longer attempted.
        if is_admin:
            leases = execute_query("""
                SELECT 
                    l.LEASE_ID,
                    p.POND_NAME,
                    f.FARM_NAME,
                    l.LESSOR_NAME,
                    l.LEASE_AMOUNT,
                    l.LEASE_START_DATE,
                    l.LEASE_END_DATE,
                    l.LEASE_STATUS
                FROM POND_LEASE_T l
                JOIN POND_T p ON l.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                ORDER BY l.LEASE_ID DESC
            """, fetchall=True)
        else:
            leases = execute_query("""
                SELECT 
                    l.LEASE_ID,
                    p.POND_NAME,
                    f.FARM_NAME,
                    l.LESSOR_NAME,
                    l.LEASE_AMOUNT,
                    l.LEASE_START_DATE,
                    l.LEASE_END_DATE,
                    l.LEASE_STATUS
                FROM POND_LEASE_T l
                JOIN POND_T p ON l.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY l.LEASE_ID DESC
            """, (user_id,), fetchall=True)

        return jsonify({'success': True, 'leases': leases or []}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
