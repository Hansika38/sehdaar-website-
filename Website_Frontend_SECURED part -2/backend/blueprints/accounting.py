from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

accounting_bp = Blueprint('accounting', __name__)

def _is_admin(user):
    return user.get('roleName') == 'SUPER_ADMIN'

@accounting_bp.route('/summary', methods=['GET'])
@token_required
def get_accounting_summary():
    """
    Get consolidated Profit & Loss statement for Farmer or Super Admin.

    FIXES APPLIED:
    1. BUG: `role = request.current_user.get('role')` — the JWT payload key
       is 'roleName', not 'role' (see security.py/app.py's generate_jwt call).
       This meant `role == 'SUPER_ADMIN'` was always False — real admins
       never got the company-wide view, they silently fell into the
       per-user branch instead. Not a security hole (it failed toward the
       MORE restrictive behavior, not less), but it meant this feature never
       worked for anyone. Fixed to read 'roleName'.
    2. SECURITY FIX (IDOR / broken scoping): the per-user branch filtered
       leases with `WHERE l.LESSEE_USER_ID = %s` — POND_LEASE_T has no such
       column in this schema at all, so that query always threw an
       exception. Scoping now goes through the same POND_ID -> FARM_T.USER_ID
       path used everywhere else in this codebase.
    3. BUG: queried `l.STATUS`, `l.START_DATE`, `l.END_DATE` — the real
       columns are `LEASE_STATUS`, `LEASE_START_DATE`, `LEASE_END_DATE`.
    4. BUG: queried `FEEDING_LOG_T` (doesn't exist anywhere in the schema),
       `FISH_REPORT_T.HARVEST_WEIGHT_KG` (doesn't exist — that table only
       tracks fish counts/weights/mortality, not harvest sales), and
       `MEDICAL_RECORD_T.COST_INR` (doesn't exist). There's currently no
       schema support for feed cost, harvest revenue, or treatment cost
       tracking — rather than invent numbers from nonexistent columns
       (which would just be fake data shown as real financials), those
       figures are returned as 0 with an explicit `dataAvailable: false`
       flag so the frontend can show "not tracked yet" instead of a
       fabricated P&L. This needs a real product/schema decision, not a
       silent guess, before real financial figures can be shown here.
    """
    user = request.current_user
    user_id = user.get('userId')
    is_admin = _is_admin(user)

    try:
        if is_admin:
            lease_row = execute_query(
                "SELECT COALESCE(SUM(LEASE_AMOUNT), 0) as total FROM POND_LEASE_T WHERE LEASE_STATUS = 'ACTIVE' AND ENABLED = 1",
                fetchone=True
            )
        else:
            lease_row = execute_query("""
                SELECT COALESCE(SUM(l.LEASE_AMOUNT), 0) as total
                FROM POND_LEASE_T l
                JOIN POND_T p ON l.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s AND l.LEASE_STATUS = 'ACTIVE' AND l.ENABLED = 1
            """, (user_id,), fetchone=True)

        lease_exp = float(lease_row.get('total', 0)) if lease_row else 0.0

        # Feed expense, harvest revenue, and treatment cost have no backing
        # columns in the current schema — see fix #4 above.
        feed_exp = 0.0
        med_exp = 0.0
        revenue = 0.0
        total_expenses = lease_exp + feed_exp + med_exp
        net_profit = revenue - total_expenses

        return jsonify({
            'success': True,
            'dataAvailable': {
                'pondLeases': True,
                'feedProcurement': False,
                'medicalTreatment': False,
                'harvestRevenue': False
            },
            'summary': {
                'totalRevenue': revenue,
                'expenses': {
                    'pondLeases': lease_exp,
                    'feedProcurement': feed_exp,
                    'medicalTreatment': med_exp,
                    'totalExpenses': total_expenses
                },
                'netProfit': net_profit,
                'profitMarginPercent': round((net_profit / revenue * 100), 2) if revenue > 0 else 0
            }
        }), 200
    except Exception as e:
        print(f"Error fetching accounting summary: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@accounting_bp.route('/leases', methods=['GET'])
@token_required
def get_pond_leases():
    """List pond lease payments and agreements."""
    user = request.current_user
    is_admin = _is_admin(user)
    try:
        # SECURITY FIX (IDOR): this had no ownership scoping at all — every
        # authenticated user could see every farm's lease agreements and
        # payment amounts, admin or not. Also fixed l.STATUS -> LEASE_STATUS
        # and removed the join on LESSEE_USER_ID (column doesn't exist).
        base_query = """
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
        """
        if is_admin:
            leases = execute_query(base_query + " ORDER BY l.LEASE_ID DESC", fetchall=True)
        else:
            leases = execute_query(
                base_query + " WHERE f.USER_ID = %s ORDER BY l.LEASE_ID DESC",
                (user.get('userId'),), fetchall=True
            )
        return jsonify({'success': True, 'leases': leases}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
