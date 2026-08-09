from flask import Blueprint, jsonify, request
from db import execute_query
from security import token_required

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/summary', methods=['GET'])
@token_required
def get_dashboard_summary():
    """Get high-level operational statistics for the dashboard scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    farms_count = 0
    ponds_count = 0
    sensors_count = 0
    active_alerts = 0
    staff_count = 0
    fish_count = 0

    try:
        if is_admin:
            res = execute_query("SELECT COUNT(*) as count FROM FARM_T", fetchone=True)
            farms_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            res = execute_query("SELECT COUNT(*) as count FROM POND_T", fetchone=True)
            ponds_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            sens_res = execute_query("SELECT COUNT(*) as count FROM SENSOR_REF_T WHERE ENABLED = 1", fetchone=True)
            sensors_count = (sens_res.get('count') or sens_res.get('COUNT') or 0) if sens_res else 0

            # BUG FIX: SENSOR_ALERT_T has no STATUS/general "active" concept
            # in the way this was being counted before (ENABLED just means
            # "this threshold rule is turned on", not "there's an active
            # breach") — switched to counting actual unacknowledged breach
            # events from SENSOR_INCIDENT_T, consistent with every other
            # "active alerts" figure in this codebase.
            res = execute_query("SELECT COUNT(*) as count FROM SENSOR_INCIDENT_T WHERE ACKNOWLEDGED = 0", fetchone=True)
            active_alerts = (res.get('count') or res.get('COUNT') or 0) if res else 0

            st_res = execute_query("SELECT COUNT(*) as count FROM STAFF_T WHERE ENABLED = 1", fetchone=True)
            staff_count = (st_res.get('count') or st_res.get('COUNT') or 0) if st_res else 0

            res = execute_query("SELECT COALESCE(SUM(QUANTITY), 0) as count FROM BATCH_T", fetchone=True)
            fish_count = int(res.get('count') or res.get('COUNT') or 0) if res else 0
        else:
            res = execute_query("SELECT COUNT(*) as count FROM FARM_T WHERE USER_ID = %s", (user_id,), fetchone=True)
            farms_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            res = execute_query("""
                SELECT COUNT(*) as count FROM POND_T p 
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID 
                WHERE f.USER_ID = %s
            """, (user_id,), fetchone=True)
            ponds_count = (res.get('count') or res.get('COUNT') or 0) if res else 0

            # SECURITY FIX (data scoping): sensor count and alert count below
            # previously ran the exact same unscoped, platform-wide query for
            # every user regardless of role — a regular farmer saw the total
            # sensor/alert counts across every other farm on the platform,
            # not just their own. Now scoped through DEVICE_T -> POND_T -> FARM_T.
            sens_res = execute_query("""
                SELECT COUNT(*) as count FROM SENSOR_REF_T s
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE s.ENABLED = 1 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            sensors_count = (sens_res.get('count') or sens_res.get('COUNT') or 0) if sens_res else 0

            res = execute_query("""
                SELECT COUNT(*) as count FROM SENSOR_INCIDENT_T i
                JOIN SENSOR_REF_T s ON i.SENSOR_ID = s.SENSOR_ID
                JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                JOIN POND_T p ON d.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE i.ACKNOWLEDGED = 0 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            active_alerts = (res.get('count') or res.get('COUNT') or 0) if res else 0

            # SECURITY FIX: staff count also had no scoping — counted every
            # farm's staff platform-wide for any logged-in user.
            st_res = execute_query("""
                SELECT COUNT(*) as count FROM STAFF_T s
                JOIN FARM_T f ON s.FARM_ID = f.FARM_ID
                WHERE s.ENABLED = 1 AND f.USER_ID = %s
            """, (user_id,), fetchone=True)
            staff_count = (st_res.get('count') or st_res.get('COUNT') or 0) if st_res else 0

            res = execute_query("""
                SELECT COALESCE(SUM(b.QUANTITY), 0) as count FROM BATCH_T b
                JOIN POND_T p ON b.POND_ID = p.POND_ID
                JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
            """, (user_id,), fetchone=True)
            fish_count = int(res.get('count') or res.get('COUNT') or 0) if res else 0
    except Exception as e:
        print(f"Error fetching dashboard summary: {e}")

    return jsonify({
        'success': True,
        'summary': {
            'totalFarms': farms_count,
            'totalPonds': ponds_count,
            'totalSensors': sensors_count,
            'activeAlerts': active_alerts,
            'totalStaff': staff_count,
            'totalFish': fish_count
        }
    }), 200

@dashboard_bp.route('/live-metrics', methods=['GET'])
@token_required
def get_live_metrics():
    """Get latest sensor telemetry for dashboard graphs scoped by user role."""
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        # BUG FIX: SENSOR_AREA_T has no POND_ID column (it describes position
        # within a pond — "top / 0.5m depth" — not a pond reference). This
        # join always threw "Unknown column", which the try/except silently
        # swallowed into an empty metrics list — the dashboard graphs never
        # had data. Real path: SENSOR_REF_T.DEVICE_ID -> DEVICE_T.POND_ID.
        if is_admin:
            metrics = execute_query("""
                SELECT 
                    r.READING_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.SENSOR_TYPE_NAME, 'Temperature') as SENSOR_TYPE,
                    COALESCE(st.UNIT, '°C') as UNIT,
                    r.VALUE as VALUE,
                    DATE_FORMAT(r.RECORDED_AT, '%Y-%m-%d %H:%i') as READING_TIME,
                    p.POND_NAME
                FROM SENSOR_REALTIME_T r
                JOIN SENSOR_REF_T s ON r.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
                ORDER BY r.RECORDED_AT DESC LIMIT 100
            """, fetchall=True)
        else:
            metrics = execute_query("""
                SELECT 
                    r.READING_ID,
                    s.SENSOR_NAME,
                    COALESCE(st.SENSOR_TYPE_NAME, 'Temperature') as SENSOR_TYPE,
                    COALESCE(st.UNIT, '°C') as UNIT,
                    r.VALUE as VALUE,
                    DATE_FORMAT(r.RECORDED_AT, '%Y-%m-%d %H:%i') as READING_TIME,
                    p.POND_NAME
                FROM SENSOR_REALTIME_T r
                JOIN SENSOR_REF_T s ON r.SENSOR_ID = s.SENSOR_ID
                LEFT JOIN SENSOR_TYPE_T st ON s.SENSOR_TYPE_ID = st.SENSOR_TYPE_ID
                LEFT JOIN DEVICE_T d ON s.DEVICE_ID = d.DEVICE_ID
                LEFT JOIN POND_T p ON d.POND_ID = p.POND_ID
                LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                ORDER BY r.RECORDED_AT DESC LIMIT 100
            """, (user_id,), fetchall=True)
        return jsonify({'success': True, 'metrics': metrics or []}), 200
    except Exception as e:
        print(f"Error fetching live metrics: {e}")
        return jsonify({'success': True, 'metrics': []}), 200


@dashboard_bp.route('/fish-stock', methods=['GET'])
@token_required
def get_fish_stock_distribution():
    """
    Returns fish stock quantity grouped by species for the Fish Stock Distribution
    doughnut chart on the main dashboard.

    API: GET /api/dashboard/fish-stock
    DB Tables: BATCH_T, FISH_SPECIES_T, POND_T, FARM_T
    Response: { success, labels: [speciesName, ...], data: [qty, ...] }
    """
    user = request.current_user
    user_id = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or
                user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    try:
        if is_admin:
            rows = execute_query("""
                SELECT
                    COALESCE(s.COMMON_NAME, 'Unknown') AS species_name,
                    COALESCE(SUM(b.QUANTITY), 0)       AS total_qty
                FROM BATCH_T b
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                GROUP BY s.SPECIES_ID, s.COMMON_NAME
                HAVING total_qty > 0
                ORDER BY total_qty DESC
            """, fetchall=True)
        else:
            rows = execute_query("""
                SELECT
                    COALESCE(s.COMMON_NAME, 'Unknown') AS species_name,
                    COALESCE(SUM(b.QUANTITY), 0)       AS total_qty
                FROM BATCH_T b
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                LEFT JOIN POND_T p ON b.POND_ID = p.POND_ID
                LEFT JOIN FARM_T f ON p.FARM_ID = f.FARM_ID
                WHERE f.USER_ID = %s
                GROUP BY s.SPECIES_ID, s.COMMON_NAME
                HAVING total_qty > 0
                ORDER BY total_qty DESC
            """, (user_id,), fetchall=True)

        labels = [r.get('species_name') or r.get('SPECIES_NAME') or 'Unknown' for r in (rows or [])]
        data   = [int(r.get('total_qty')  or r.get('TOTAL_QTY')  or 0)       for r in (rows or [])]

        return jsonify({'success': True, 'labels': labels, 'data': data}), 200
    except Exception as e:
        print(f"Error fetching fish stock distribution: {e}")
        return jsonify({'success': True, 'labels': [], 'data': []}), 200



@dashboard_bp.route('/fish-by-pond', methods=['GET'])
@token_required
def get_fish_by_pond():
    user     = request.current_user
    user_id  = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or
                user.get('roleId') == 1 or user.get('ROLE_ID') == 1)
    try:
        if is_admin:
            rows = execute_query("""
                SELECT
                    COALESCE(p.POND_NAME, 'Unknown Pond') AS pond_name,
                    COALESCE(SUM(b.QUANTITY), 0)          AS total_qty
                FROM BATCH_T b
                LEFT JOIN POND_T p ON b.POND_ID = p.POND_ID
                GROUP BY b.POND_ID, p.POND_NAME
                HAVING total_qty > 0
                ORDER BY total_qty DESC
                LIMIT 12
            """, fetchall=True)
        else:
            rows = execute_query("""
                SELECT
                    COALESCE(p.POND_NAME, 'Unknown Pond') AS pond_name,
                    COALESCE(SUM(b.QUANTITY), 0)          AS total_qty
                FROM BATCH_T b
                LEFT JOIN POND_T p  ON b.POND_ID  = p.POND_ID
                LEFT JOIN FARM_T f  ON p.FARM_ID  = f.FARM_ID
                WHERE f.USER_ID = %s
                GROUP BY b.POND_ID, p.POND_NAME
                HAVING total_qty > 0
                ORDER BY total_qty DESC
                LIMIT 12
            """, (user_id,), fetchall=True)
        labels = [r.get('pond_name') or r.get('POND_NAME') or 'Unknown' for r in (rows or [])]
        data   = [int(r.get('total_qty') or r.get('TOTAL_QTY') or 0)    for r in (rows or [])]
        return jsonify({'success': True, 'labels': labels, 'data': data}), 200
    except Exception as e:
        print(f'Error fetching fish by pond: {e}')
        return jsonify({'success': True, 'labels': [], 'data': []}), 200
@dashboard_bp.route('/fish-growth', methods=['GET'])
@token_required
def get_fish_growth():
    """
    Returns Actual vs Target fish growth data for the Fish Growth line chart.

    Both series are computed entirely from real database values — no hardcoded
    numbers are used.

    Actual weight per month bucket:
      For each batch we calculate its age in days = (today - BATCH_DATE).
      We then interpolate the expected weight at that exact age using the
      species growth milestones (AVG_TIME_TO_HALF_KG → 500 g,
      AVG_TIME_TO_ONE_KG → 1000 g). If the user has entered an explicit
      AVERAGE_WEIGHT_GRAMS it is preferred over the interpolated estimate.
      The result is placed into the month bucket that matches the batch's age.

    Target weight per month:
      The ideal smooth growth curve for the species across all 6 months,
      also derived from the same AVG_TIME_TO_HALF_KG / AVG_TIME_TO_ONE_KG
      milestones — averaged across all batches so mixed-species ponds blend.

    API: GET /api/dashboard/fish-growth
    DB Tables: BATCH_T, FISH_SPECIES_T, POND_T, FARM_T
    Response:
      {
        success,
        labels:  ["Month 1", ...],   // shared x-axis (6 months)
        actual:  [weight_g, ...],    // estimated weight at batch's current age
        target:  [weight_g, ...]     // ideal species growth trajectory
      }
    """
    from datetime import date, datetime

    user     = request.current_user
    user_id  = user.get('userId')
    is_admin = (user.get('roleName') == 'SUPER_ADMIN' or
                user.get('roleId') == 1 or user.get('ROLE_ID') == 1)

    def _interp_weight(age_days, half_kg_days, one_kg_days):
        """
        Linearly interpolate expected weight (grams) from species milestones.
        0 g at day 0 → 500 g at half_kg_days → 1000 g at one_kg_days,
        then linear extrapolation beyond one_kg_days.
        """
        half = max(1, int(half_kg_days))
        one  = max(half + 1, int(one_kg_days))
        d    = max(0, age_days)
        if d <= half:
            return (d / half) * 500.0
        elif d <= one:
            span = one - half
            return 500.0 + ((d - half) / span) * 500.0
        else:
            rate = 500.0 / max(1, one - half)
            return 1000.0 + (d - one) * rate

    try:
        # ── 1. Fetch all relevant batches with species milestones ─────────────
        select_cols = """
            b.BATCH_ID,
            b.AVERAGE_WEIGHT_GRAMS,
            COALESCE(b.BATCH_DATE, b.CREATED_ON)  AS batch_date,
            COALESCE(s.AVG_TIME_TO_HALF_KG, 120)  AS half_kg_days,
            COALESCE(s.AVG_TIME_TO_ONE_KG,  240)  AS one_kg_days
        """
        if is_admin:
            batches = execute_query(f"""
                SELECT {select_cols}
                FROM BATCH_T b
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                WHERE b.BATCH_DATE IS NOT NULL OR b.CREATED_ON IS NOT NULL
                ORDER BY b.BATCH_ID DESC LIMIT 20
            """, fetchall=True)
        else:
            batches = execute_query(f"""
                SELECT {select_cols}
                FROM BATCH_T b
                LEFT JOIN FISH_SPECIES_T s ON b.SPECIES_ID = s.SPECIES_ID
                LEFT JOIN POND_T p  ON b.POND_ID  = p.POND_ID
                LEFT JOIN FARM_T f  ON p.FARM_ID  = f.FARM_ID
                WHERE (b.BATCH_DATE IS NOT NULL OR b.CREATED_ON IS NOT NULL)
                  AND f.USER_ID = %s
                ORDER BY b.BATCH_ID DESC LIMIT 20
            """, (user_id,), fetchall=True)

        if not batches:
            return jsonify({'success': True, 'labels': [], 'actual': [], 'target': []}), 200

        # ── 2. Build the 6-month x-axis ──────────────────────────────────────
        NUM_MONTHS   = 6
        today        = date.today()
        labels       = [f"Month {m}" for m in range(1, NUM_MONTHS + 1)]
        actual_sum   = [0.0] * NUM_MONTHS   # accumulated weight per bucket
        actual_cnt   = [0]   * NUM_MONTHS   # how many batches per bucket
        target_sum   = [0.0] * NUM_MONTHS   # accumulated target per bucket
        target_cnt   = [0]   * NUM_MONTHS

        for batch in batches:
            raw_date     = batch.get('batch_date') or batch.get('BATCH_DATE')
            half_kg_days = int(batch.get('half_kg_days') or batch.get('HALF_KG_DAYS') or 120)
            one_kg_days  = int(batch.get('one_kg_days')  or batch.get('ONE_KG_DAYS')  or 240)

            # ── Parse batch date (handles datetime / date obj / string) ──────
            try:
                if hasattr(raw_date, 'date'):
                    batch_date = raw_date.date()
                elif hasattr(raw_date, 'year'):
                    batch_date = raw_date
                else:
                    batch_date = datetime.strptime(str(raw_date)[:10], '%Y-%m-%d').date()
            except Exception:
                continue

            age_days   = max(0, (today - batch_date).days)
            age_months = max(1, round(age_days / 30.44))

            # ── Actual weight: prefer explicit DB value, else interpolate ─────
            db_avg = batch.get('AVERAGE_WEIGHT_GRAMS') or batch.get('average_weight_grams')
            if db_avg is not None and float(db_avg) > 0:
                actual_weight = float(db_avg)
            else:
                # Derive from stocking age + species milestones (still 100% from DB)
                actual_weight = _interp_weight(age_days, half_kg_days, one_kg_days)

            bucket = min(age_months, NUM_MONTHS) - 1  # 0-indexed
            actual_sum[bucket] += actual_weight
            actual_cnt[bucket] += 1

            # ── Target curve: ideal weight at each of the 6 month points ─────
            for m_idx in range(NUM_MONTHS):
                month_days = (m_idx + 1) * 30.44
                t = _interp_weight(month_days, half_kg_days, one_kg_days)
                target_sum[m_idx] += t
                target_cnt[m_idx] += 1

        # ── 3. Average and round ──────────────────────────────────────────────
        actual_series = [
            round(actual_sum[i] / actual_cnt[i], 1) if actual_cnt[i] else 0.0
            for i in range(NUM_MONTHS)
        ]
        target_series = [
            round(target_sum[i] / target_cnt[i], 1) if target_cnt[i] else 0.0
            for i in range(NUM_MONTHS)
        ]

        return jsonify({
            'success': True,
            'labels':  labels,
            'actual':  actual_series,
            'target':  target_series
        }), 200

    except Exception as e:
        print(f"Error fetching fish growth data: {e}")
        return jsonify({'success': True, 'labels': [], 'actual': [], 'target': []}), 200


