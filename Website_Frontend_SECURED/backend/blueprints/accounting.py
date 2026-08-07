from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

accounting_bp = Blueprint('accounting', __name__)

@accounting_bp.route('/summary', methods=['GET'])
@token_required
def get_accounting_summary():
    """
    Get consolidated Profit & Loss statement for Farmer or Super Admin.
    Calculates total harvest revenue vs pond lease, feed, staff, and medical expenses.
    """
    user_id = request.current_user.get('userId')
    role = request.current_user.get('role')

    try:
        if role == 'SUPER_ADMIN':
            query = """
                SELECT 
                    (SELECT COALESCE(SUM(LEASE_AMOUNT), 0) FROM POND_LEASE_T WHERE STATUS = 'ACTIVE') as TOTAL_LEASE_EXPENSE,
                    (SELECT COALESCE(SUM(QUANTITY_KG * 45), 0) FROM FEEDING_LOG_T) as TOTAL_FEED_EXPENSE,
                    (SELECT COALESCE(SUM(COST_INR), 0) FROM MEDICAL_RECORD_T) as TOTAL_MEDICAL_EXPENSE,
                    (SELECT COALESCE(SUM(HARVEST_WEIGHT_KG * 180), 0) FROM FISH_REPORT_T) as TOTAL_HARVEST_REVENUE
            """
            params = ()
        else:
            query = """
                SELECT 
                    (SELECT COALESCE(SUM(l.LEASE_AMOUNT), 0) 
                     FROM POND_LEASE_T l 
                     WHERE l.LESSEE_USER_ID = %s AND l.STATUS = 'ACTIVE') as TOTAL_LEASE_EXPENSE,
                    (SELECT COALESCE(SUM(fl.QUANTITY_KG * 45), 0) 
                     FROM FEEDING_LOG_T fl
                     JOIN POND_T p ON fl.POND_ID = p.POND_ID
                     JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                     WHERE f.USER_ID = %s) as TOTAL_FEED_EXPENSE,
                    (SELECT COALESCE(SUM(m.COST_INR), 0) 
                     FROM MEDICAL_RECORD_T m
                     JOIN POND_T p ON m.POND_ID = p.POND_ID
                     JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                     WHERE f.USER_ID = %s) as TOTAL_MEDICAL_EXPENSE,
                    (SELECT COALESCE(SUM(fr.HARVEST_WEIGHT_KG * 180), 0) 
                     FROM FISH_REPORT_T fr
                     JOIN POND_T p ON fr.POND_ID = p.POND_ID
                     JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                     WHERE f.USER_ID = %s) as TOTAL_HARVEST_REVENUE
            """
            params = (user_id, user_id, user_id, user_id)

        result = execute_query(query, params, fetchone=True) or {}

        lease_exp = float(result.get('TOTAL_LEASE_EXPENSE', 0))
        feed_exp = float(result.get('TOTAL_FEED_EXPENSE', 0))
        med_exp = float(result.get('TOTAL_MEDICAL_EXPENSE', 0))
        revenue = float(result.get('TOTAL_HARVEST_REVENUE', 0))
        total_expenses = lease_exp + feed_exp + med_exp
        net_profit = revenue - total_expenses

        return jsonify({
            'success': True,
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
        return jsonify({'success': False, 'message': str(e)}), 500

@accounting_bp.route('/leases', methods=['GET'])
@token_required
def get_pond_leases():
    """List pond lease payments and agreements."""
    try:
        leases = execute_query("""
            SELECT 
                l.LEASE_ID,
                p.POND_NAME,
                f.FARM_NAME,
                l.LESSOR_NAME,
                u.DISPLAY_NAME as LESSEE_NAME,
                l.LEASE_AMOUNT,
                l.START_DATE,
                l.END_DATE,
                l.STATUS
            FROM POND_LEASE_T l
            JOIN POND_T p ON l.POND_ID = p.POND_ID
            JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
            LEFT JOIN USER_T u ON l.LESSEE_USER_ID = u.USER_ID
            ORDER BY l.LEASE_ID DESC
        """, fetchall=True)
        return jsonify({'success': True, 'leases': leases}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
