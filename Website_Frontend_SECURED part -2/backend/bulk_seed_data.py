"""
bulk_seed_data.py — Realistic bulk test data generator for FISH_FARM_DB
=========================================================================
WHAT THIS DOES
  Inserts a real-world-sized amount of data across every table the
  frontend actually reads from, so you can properly stress-test the
  dashboard, listing pages, pagination, filters, and Add/Edit forms —
  not just confirm they don't crash on an empty database.

  This is separate from database/seed_test_data.sql (which only creates
  2 farms + 2 logins as *minimum* fixtures for the dumper scripts).
  This script goes much further: ~5 farms, ~20 ponds, dozens of
  devices/sensors, THOUSANDS of sensor readings, staff, tasks, fish
  batches, medical records, and visitor logs.

WHERE TO PLACE IT
  Put this file in your backend/ folder (same folder as app.py, db.py).
  It reuses your existing .env file — no new credentials needed.

HOW TO RUN
  cd backend
  venv\\Scripts\\activate          (Windows)  OR  source venv/bin/activate (Mac/Linux)
  python bulk_seed_data.py

  It will ask you to confirm before writing anything.

SAFETY
  - Every row this script inserts is tagged so it's identifiable:
      FARM_NAME starts with "BULK "
      STAFF first/last names come from a fixed pool (see NAMES below)
  - It does NOT touch LOGIN_T/USER_T beyond reusing the admin test
    account already created by init_db.py — run init_db.py FIRST.
  - It does NOT delete or modify any existing row. Safe to re-run;
    running it twice just adds a second batch (harmless, just more data).
  - To undo: see the cleanup SQL printed at the end of this script's output.
"""

import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

try:
    from dotenv import dotenv_values
    ENV_PATH = Path(__file__).parent / '.env'
    _env_file = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
except Exception:
    _env_file = {}


def _env(key, default=''):
    return _env_file.get(key) or os.getenv(key) or default


def get_conn():
    use_ssl = _env('DB_SSL', 'false').lower() == 'true'
    config = {
        'host': _env('DB_HOST', 'localhost'),
        'port': int(_env('DB_PORT', '3306')),
        'user': _env('DB_USER', 'root'),
        'password': _env('DB_PASSWORD', ''),
        'database': _env('DB_NAME', 'fish_farm_db'),
        'cursorclass': DictCursor,
        'autocommit': True,
    }
    if use_ssl:
        config['ssl'] = {'ssl_disabled': False}
    return pymysql.connect(**config)


# ---------------------------------------------------------------------------
# Reference data pools (kept realistic for an Indian aquaculture context)
# ---------------------------------------------------------------------------
FARM_LOCATIONS = [
    ("Thrissur, Kerala", 10.5276, 76.2144),
    ("Kollam, Kerala", 8.8932, 76.6141),
    ("Ludhiana, Punjab", 30.9010, 75.8573),
    ("Amritsar, Punjab", 31.6340, 74.8723),
    ("Bathinda, Punjab", 30.2110, 74.9455),
]
FARM_TYPES = ['POND_FARM', 'RAS', 'MIXED']
FIRST_NAMES = ['Rajesh', 'Suresh', 'Manpreet', 'Harpreet', 'Gurjit', 'Baldev',
               'Amandeep', 'Priya', 'Anitha', 'Sandeep', 'Arjun', 'Vikram',
               'Nisha', 'Ramesh', 'Kavya', 'Deepak', 'Sunita', 'Manoj']
LAST_NAMES = ['Kumar', 'Singh', 'Nair', 'Menon', 'Kaur', 'Raj', 'Sharma',
              'Pillai', 'Varma', 'Reddy']
DESIGNATIONS = ['Pond Technician', 'Feed Manager', 'Water Quality Officer',
                'Hatchery Lead', 'Aerator Operator', 'Regional Manager']
STAFF_TYPES = ['WORKER', 'SUPERVISOR', 'MANAGER']
SENSOR_TYPES = [
    ('Temperature', '°C', 15, 40),
    ('Dissolved Oxygen', 'mg/L', 2, 12),
    ('pH Level', 'pH', 5.5, 9.5),
    ('Salinity', 'PSU', 0, 35),
    ('Turbidity', 'NTU', 0, 100),
]
SENSOR_AREAS = [
    ('Upper Surface', 'SURFACE', 'CENTRE'),
    ('Mid Water Column', 'MID', 'CENTRE'),
    ('Bottom Layer', 'BOTTOM', 'CENTRE'),
    ('Inlet Point', 'SURFACE', 'INLET'),
]
FISH_SPECIES = [
    ('Rohu', 'Labeo rohita', 180, 360, 540, 22, 32, 7.0, 8.5, 4.0),
    ('Catla', 'Catla catla', 150, 300, 480, 24, 34, 7.2, 8.5, 4.5),
    ('Mrigal', 'Cirrhinus cirrhosus', 200, 380, 600, 20, 32, 6.8, 8.2, 3.5),
    ('Tilapia', 'Oreochromis niloticus', 140, 280, 420, 20, 35, 6.0, 9.0, 3.0),
    ('Grass Carp', 'Ctenopharyngodon idella', 160, 320, 450, 18, 30, 7.0, 8.2, 3.8),
]
JOB_CATALOGUE = [
    ('Daily Feeding', 'FEEDING', 'DAILY', 0.5),
    ('Net Cleaning', 'CLEANING', 'WEEKLY', 2.0),
    ('Water Testing', 'MEDICAL', 'DAILY', 1.0),
    ('Fish Counting', 'COUNTING', 'MONTHLY', 3.0),
    ('Aerator Maintenance', 'MAINTENANCE', 'WEEKLY', 1.5),
    ('Sludge Removal', 'MAINTENANCE', 'FORTNIGHTLY', 4.0),
]
CONDITIONS_OBSERVED = [
    'Tail fin rot symptoms detected', 'Argulus (lice) outbreak',
    'Fungal gill lesions observed', 'Reduced feeding activity',
    'White spot disease suspected', 'Erratic swimming behaviour',
]
VISITOR_PURPOSES = ['COMMERCIAL', 'REGULATORY', 'EDUCATION', 'INSPECTION', 'PERSONAL']


def rand_decimal(lo, hi, nd=2):
    return round(random.uniform(lo, hi), nd)


def main():
    print("=" * 70)
    print("BULK TEST DATA GENERATOR — FISH_FARM_DB")
    print("=" * 70)
    conn = get_conn()
    cur = conn.cursor()

    # Sanity check: make sure init_db.py has already been run
    cur.execute("SELECT l.LOGIN_ID, u.USER_ID FROM LOGIN_T l JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID WHERE l.LOGIN_EMAIL = 'admin@sehdaar.com'")
    admin = cur.fetchone()
    if not admin:
        print("❌ Could not find admin@sehdaar.com in the database.")
        print("   Run 'python init_db.py' first, then re-run this script.")
        conn.close()
        return
    user_id = admin['USER_ID']
    login_id = admin['LOGIN_ID']
    print(f"✅ Found admin user (USER_ID={user_id}) — all bulk data will be linked to this account.")

    confirm = input("\nThis will INSERT a large amount of test data. Continue? [y/N]: ").strip().lower()
    if confirm != 'y':
        print("Aborted — nothing was written.")
        conn.close()
        return

    now = datetime.now()
    today = date.today()

    # -----------------------------------------------------------------
    # 1. Reference tables (INSERT IGNORE — safe if already seeded)
    # -----------------------------------------------------------------
    print("\n[1/9] Seeding reference tables (sensor types, areas, species, jobs)...")
    sensor_type_ids = {}
    for name, unit, lo, hi in SENSOR_TYPES:
        cur.execute("""
            INSERT INTO SENSOR_TYPE_T (SENSOR_TYPE_NAME, UNIT, MIN_POSSIBLE_VALUE, MAX_POSSIBLE_VALUE, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, 1, %s)
            ON DUPLICATE KEY UPDATE SENSOR_TYPE_NAME = SENSOR_TYPE_NAME
        """, (name, unit, lo, hi, now))
        cur.execute("SELECT SENSOR_TYPE_ID FROM SENSOR_TYPE_T WHERE SENSOR_TYPE_NAME = %s", (name,))
        sensor_type_ids[name] = cur.fetchone()['SENSOR_TYPE_ID']

    sensor_area_ids = []
    for name, vpos, hpos in SENSOR_AREAS:
        cur.execute("""
            INSERT INTO SENSOR_AREA_T (AREA_NAME, VERTICAL_POSITION, HORIZONTAL_POSITION, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, 1, %s)
            ON DUPLICATE KEY UPDATE AREA_NAME = AREA_NAME
        """, (name, vpos, hpos, now))
        cur.execute("SELECT AREA_ID FROM SENSOR_AREA_T WHERE AREA_NAME = %s", (name,))
        sensor_area_ids.append(cur.fetchone()['AREA_ID'])

    species_ids = []
    for common, sci, d1, d2, d3, tmin, tmax, phmin, phmax, domin in FISH_SPECIES:
        cur.execute("""
            INSERT INTO FISH_SPECIES_T (COMMON_NAME, SCIENTIFIC_NAME, AVG_TIME_TO_HALF_KG, AVG_TIME_TO_ONE_KG,
                AVG_DAYS_TO_MARKET, OPTIMAL_TEMP_MIN, OPTIMAL_TEMP_MAX, OPTIMAL_PH_MIN, OPTIMAL_PH_MAX, OPTIMAL_DO_MIN,
                ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, %s)
            ON DUPLICATE KEY UPDATE COMMON_NAME = COMMON_NAME
        """, (common, sci, d1, d2, d3, tmin, tmax, phmin, phmax, domin, now))
        cur.execute("SELECT SPECIES_ID FROM FISH_SPECIES_T WHERE SCIENTIFIC_NAME = %s", (sci,))
        species_ids.append(cur.fetchone()['SPECIES_ID'])

    job_ids = []
    for name, category, freq, hours in JOB_CATALOGUE:
        cur.execute("""
            INSERT INTO JOB_T (JOB_NAME, JOB_CATEGORY, FREQUENCY, ESTIMATED_HOURS, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, 1, %s)
            ON DUPLICATE KEY UPDATE JOB_NAME = JOB_NAME
        """, (name, category, freq, hours, now))
        cur.execute("SELECT JOB_ID FROM JOB_T WHERE JOB_NAME = %s", (name,))
        job_ids.append(cur.fetchone()['JOB_ID'])

    # -----------------------------------------------------------------
    # 2. Farms
    # -----------------------------------------------------------------
    print("[2/9] Creating farms...")
    farm_ids = []
    for i, (loc, lat, lon) in enumerate(FARM_LOCATIONS, start=1):
        name = f"BULK Test Farm {i} - {loc.split(',')[0]}"
        cur.execute("""
            INSERT INTO FARM_T (USER_ID, FARM_NAME, FARM_TYPE, ADDRESS, LATITUDE, LONGITUDE,
                TOTAL_AREA_ACRE, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s)
        """, (user_id, name, random.choice(FARM_TYPES), loc, lat, lon, rand_decimal(5, 30), now))
        farm_ids.append(cur.lastrowid)
    print(f"   -> {len(farm_ids)} farms created")

    # -----------------------------------------------------------------
    # 3. Ponds (3-5 per farm)
    # -----------------------------------------------------------------
    print("[3/9] Creating ponds...")
    pond_ids = []
    for farm_id in farm_ids:
        for p in range(random.randint(3, 5)):
            pond_name = f"Pond {chr(65 + p)}"
            cur.execute("""
                INSERT INTO POND_T (FARM_ID, POND_NAME, AREA_ACRE, DEPTH_METERS, WATER_SOURCE,
                    POND_TYPE, CURRENT_FISH_COUNT, ENABLED, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s)
            """, (farm_id, pond_name, rand_decimal(0.5, 5), rand_decimal(1, 3),
                  random.choice(['RIVER', 'BOREHOLE', 'MUNICIPAL', 'RAINWATER']),
                  random.choice(['PRIVATE', 'PUBLIC']), random.randint(500, 8000), now))
            pond_ids.append(cur.lastrowid)
    print(f"   -> {len(pond_ids)} ponds created")

    # -----------------------------------------------------------------
    # 4. Devices (1-2 per pond) + Sensors (one per sensor type per device)
    # -----------------------------------------------------------------
    print("[4/9] Creating devices and sensors...")
    device_ids = []
    sensor_ids = []
    for pond_id in pond_ids:
        for d in range(random.randint(1, 2)):
            factory_id = f"GW-BULK-{pond_id}-{d}-{random.randint(1000,9999)}"
            cur.execute("""
                INSERT INTO DEVICE_T (POND_ID, USER_ID, FACTORY_ID, DEVICE_ALIAS, INSTALLATION_DATE,
                    LAST_REPORTED_ON, FIRMWARE_VERSION, ENABLED, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s)
            """, (pond_id, user_id, factory_id, f"Gateway {factory_id[-4:]}",
                  today - timedelta(days=random.randint(10, 200)), now, "v2.1.4", now))
            device_id = cur.lastrowid
            device_ids.append(device_id)

            for sname, type_id in sensor_type_ids.items():
                area_id = random.choice(sensor_area_ids)
                cur.execute("""
                    INSERT INTO SENSOR_REF_T (DEVICE_ID, SENSOR_TYPE_ID, SENSOR_AREA_ID, SENSOR_NAME,
                        FACTORY_SENSOR_ID, INSTALLATION_DATE, ENABLED, CREATED_ON)
                    VALUES (%s, %s, %s, %s, %s, %s, 1, %s)
                """, (device_id, type_id, area_id, f"{sname} Probe {device_id}",
                      f"SEN-{device_id}-{type_id}", today - timedelta(days=random.randint(5, 150)), now))
                sensor_ids.append((cur.lastrowid, sname))
    print(f"   -> {len(device_ids)} devices, {len(sensor_ids)} sensors created")

    # -----------------------------------------------------------------
    # 5. Sensor realtime readings — last 48 hours, hourly, per sensor
    #    This is the bulk of the "real world data volume" test.
    # -----------------------------------------------------------------
    print("[5/9] Generating sensor readings (this is the big one, may take a minute)...")
    ranges = {name: (lo, hi) for name, unit, lo, hi in SENSOR_TYPES}
    reading_rows = []
    for sensor_id, sname in sensor_ids:
        lo, hi = ranges.get(sname, (0, 100))
        for hours_ago in range(48, 0, -1):
            ts = now - timedelta(hours=hours_ago)
            value = rand_decimal(lo, hi, 3)
            reading_rows.append((sensor_id, value, str(value), ts))
    cur.executemany("""
        INSERT INTO SENSOR_REALTIME_T (SENSOR_ID, VALUE, RAW_VALUE, RECORDED_AT)
        VALUES (%s, %s, %s, %s)
    """, reading_rows)
    print(f"   -> {len(reading_rows)} sensor readings inserted")

    # -----------------------------------------------------------------
    # 6. Sensor alert rules + a handful of open/resolved incidents
    # -----------------------------------------------------------------
    print("[6/9] Creating alert rules and sample incidents...")
    alert_count = 0
    incident_count = 0
    for sensor_id, sname in random.sample(sensor_ids, k=max(1, len(sensor_ids) // 3)):
        lo, hi = ranges.get(sname, (0, 100))
        cur.execute("""
            INSERT INTO SENSOR_ALERT_T (SENSOR_ID, ALERT_NAME, MIN_VALUE, MAX_VALUE, SEVERITY, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, 1, %s)
        """, (sensor_id, f"{sname} Threshold Alert", lo, hi,
              random.choice(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']), now))
        alert_id = cur.lastrowid
        alert_count += 1

        # BUG FIX: this used to stop here, so SENSOR_INCIDENT_T (the table
        # the Alerts & Incidents page actually reads from) always stayed
        # empty — despite the comment above promising "sample incidents".
        # Also: MIN_VALUE/MAX_VALUE here were the SAME range readings were
        # generated in, so even correct incident logic could never have
        # found a real breach. Now generates 1-3 incidents per rule with
        # values genuinely outside [lo, hi], a mix of open (unacknowledged)
        # and resolved (acknowledged), spread across the last few days.
        for _ in range(random.randint(1, 3)):
            breach_below = random.random() < 0.5
            breach_value = round(lo - random.uniform(0.5, 5.0), 2) if breach_below else round(hi + random.uniform(0.5, 5.0), 2)
            is_ack = random.random() < 0.4  # ~40% already resolved, ~60% still open
            created_on = now - timedelta(hours=random.randint(1, 72))
            ack_on = created_on + timedelta(hours=random.randint(1, 24)) if is_ack else None
            cur.execute("""
                INSERT INTO SENSOR_INCIDENT_T (ALERT_ID, SENSOR_ID, BREACH_VALUE, NOTES, ACKNOWLEDGED, ACK_BY, ACK_ON, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (alert_id, sensor_id, breach_value,
                  f"{sname} reading of {breach_value} breached {'minimum' if breach_below else 'maximum'} threshold.",
                  1 if is_ack else 0,
                  login_id if is_ack else None,
                  ack_on, created_on))
            incident_count += 1
    print(f"   -> {alert_count} alert rules created, {incident_count} incidents created")

    # -----------------------------------------------------------------
    # 7. Staff (3-6 per farm) + Tasks (5-10 per farm)
    # -----------------------------------------------------------------
    print("[7/9] Creating staff and tasks...")
    staff_ids_by_farm = {}
    for farm_id in farm_ids:
        farm_staff = []
        for s in range(random.randint(3, 6)):
            fname = random.choice(FIRST_NAMES)
            lname = random.choice(LAST_NAMES)
            cur.execute("""
                INSERT INTO STAFF_T (FARM_ID, FIRST_NAME, LAST_NAME, STAFF_TYPE, DESIGNATION,
                    CONTACT_NUMBER, EMAIL, JOIN_DATE, ENABLED, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, %s)
            """, (farm_id, fname, lname, random.choice(STAFF_TYPES), random.choice(DESIGNATIONS),
                  f"9{random.randint(100000000, 999999999)}",
                  f"{fname.lower()}.{lname.lower()}{farm_id}@sehdaar.test",
                  today - timedelta(days=random.randint(30, 900)), now))
            farm_staff.append(cur.lastrowid)
        staff_ids_by_farm[farm_id] = farm_staff

    farm_ponds = {}
    for pond_id in pond_ids:
        pass  # pond->farm map not tracked here; tasks will use farm-level only for simplicity

    # map pond_id -> farm_id for task assignment realism
    cur.execute("SELECT POND_ID, FARM_ID FROM POND_T WHERE POND_ID IN ({})".format(
        ','.join(str(p) for p in pond_ids)))
    pond_farm_map = {row['POND_ID']: row['FARM_ID'] for row in cur.fetchall()}

    task_count = 0
    for farm_id, staff_list in staff_ids_by_farm.items():
        farm_pond_ids = [p for p, f in pond_farm_map.items() if f == farm_id]
        for t in range(random.randint(5, 10)):
            assigned_to = random.choice(staff_list)
            assigned_by = random.choice(staff_list)
            pond_id = random.choice(farm_pond_ids) if farm_pond_ids else None
            job_id = random.choice(job_ids)
            completed = random.random() < 0.4
            due = today + timedelta(days=random.randint(-5, 10))
            cur.execute("""
                INSERT INTO HOUSEKEEPING_T (POND_ID, FARM_ID, JOB_ID, TASK_TYPE, TASK_DETAIL, AREA,
                    ASSIGNED_TO, ASSIGNED_BY, ASSIGNED_DATE, DUE_DATE, COMPLETED, COMPLETED_ON, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (pond_id, farm_id, job_id, random.choice(['FEEDING', 'MAINTENANCE', 'CLEANING']),
                  "Bulk-generated test task", random.choice(['North Bank', 'Feed Store', 'Pump Room']),
                  assigned_to, assigned_by, today - timedelta(days=random.randint(0, 5)), due,
                  1 if completed else 0, now if completed else None, now))
            task_count += 1
    print(f"   -> {sum(len(v) for v in staff_ids_by_farm.values())} staff, {task_count} tasks created")

    # -----------------------------------------------------------------
    # 8. Fish batches (1-3 per pond) + Medical records
    # -----------------------------------------------------------------
    print("[8/9] Creating fish batches and medical records...")
    batch_count = 0
    for pond_id in pond_ids:
        for b in range(random.randint(1, 3)):
            species_id = random.choice(species_ids)
            qty = random.randint(200, 5000)
            batch_date = today - timedelta(days=random.randint(10, 300))
            try:
                cur.execute("""
                    INSERT INTO BATCH_T (SPECIES_ID, POND_ID, BATCH_DATE, QUANTITY, BATCH_STATUS, ENABLED, CREATED_ON)
                    VALUES (%s, %s, %s, %s, 'OPEN', 1, %s)
                """, (species_id, pond_id, batch_date, qty, now))
                batch_count += 1
            except pymysql.err.IntegrityError:
                pass  # duplicate species+pond+date combo, skip

    medical_count = 0
    for pond_id in random.sample(pond_ids, k=max(1, len(pond_ids) // 2)):
        cur.execute("""
            INSERT INTO MEDICAL_RECORD_T (POND_ID, RECORD_DATE, CONDITION_OBSERVED, MORTALITY_COUNT,
                RESOLVED, ENABLED, CREATED_ON)
            VALUES (%s, %s, %s, %s, %s, 1, %s)
        """, (pond_id, today - timedelta(days=random.randint(1, 60)),
              random.choice(CONDITIONS_OBSERVED), random.randint(0, 25),
              1 if random.random() < 0.6 else 0, now))
        medical_count += 1
    print(f"   -> {batch_count} fish batches, {medical_count} medical records created")

    # -----------------------------------------------------------------
    # 9. Visitor logs
    # -----------------------------------------------------------------
    print("[9/9] Creating visitor logs...")
    visitor_count = 0
    for farm_id in farm_ids:
        for v in range(random.randint(2, 5)):
            host = random.choice(staff_ids_by_farm[farm_id]) if staff_ids_by_farm[farm_id] else None
            cur.execute("""
                INSERT INTO VISITOR_LOG_T (FARM_ID, VISITOR_NAME, VISITOR_COMPANY, CONTACT_NUMBER,
                    PURPOSE, VISIT_DATE, TIME_IN, HOST_STAFF_ID, CREATED_ON)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (farm_id, f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}",
                  random.choice(['Kerala Fisheries Dept', 'AquaSupply Co.', None]),
                  f"9{random.randint(100000000, 999999999)}", random.choice(VISITOR_PURPOSES),
                  today - timedelta(days=random.randint(0, 45)),
                  f"{random.randint(9,17):02d}:{random.choice(['00','15','30','45'])}:00",
                  host, now))
            visitor_count += 1
    print(f"   -> {visitor_count} visitor logs created")

    conn.close()

    print("\n" + "=" * 70)
    print("✅ DONE. Summary:")
    print(f"   Farms: {len(farm_ids)}  |  Ponds: {len(pond_ids)}  |  Devices: {len(device_ids)}")
    print(f"   Sensors: {len(sensor_ids)}  |  Readings: {len(reading_rows)}  |  Alerts: {alert_count}  |  Incidents: {incident_count}")
    print(f"   Staff: {sum(len(v) for v in staff_ids_by_farm.values())}  |  Tasks: {task_count}")
    print(f"   Batches: {batch_count}  |  Medical records: {medical_count}  |  Visitors: {visitor_count}")
    print("=" * 70)
    print("\nLog in as admin@sehdaar.com and check the Dashboard / Farms / Ponds /")
    print("Devices / Sensors / Staff / Tasks pages — they should now show real volume.")
    print("\nTo remove ALL bulk data later, run this SQL (deletes only rows this")
    print("script created, identified by the 'BULK ' farm name prefix and cascading FKs):")
    print("""
    DELETE FROM SENSOR_REALTIME_T WHERE SENSOR_ID IN (
        SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID IN (
            SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID IN (
                SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
                    SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'))));
    DELETE FROM SENSOR_INCIDENT_T WHERE SENSOR_ID IN (
        SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID IN (
            SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID IN (
                SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
                    SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'))));
    DELETE FROM SENSOR_ALERT_T WHERE SENSOR_ID IN (
        SELECT SENSOR_ID FROM SENSOR_REF_T WHERE DEVICE_ID IN (
            SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID IN (
                SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
                    SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'))));
    DELETE FROM SENSOR_REF_T WHERE DEVICE_ID IN (
        SELECT DEVICE_ID FROM DEVICE_T WHERE POND_ID IN (
            SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
                SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %')));
    DELETE FROM DEVICE_T WHERE POND_ID IN (
        SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
            SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'));
    DELETE FROM BATCH_T WHERE POND_ID IN (
        SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
            SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'));
    DELETE FROM MEDICAL_RECORD_T WHERE POND_ID IN (
        SELECT POND_ID FROM POND_T WHERE FARM_ID IN (
            SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %'));
    DELETE FROM HOUSEKEEPING_T WHERE FARM_ID IN (
        SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %');
    DELETE FROM VISITOR_LOG_T WHERE FARM_ID IN (
        SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %');
    DELETE FROM STAFF_T WHERE FARM_ID IN (
        SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %');
    DELETE FROM POND_T WHERE FARM_ID IN (
        SELECT FARM_ID FROM FARM_T WHERE FARM_NAME LIKE 'BULK %');
    DELETE FROM FARM_T WHERE FARM_NAME LIKE 'BULK %';
    """)


if __name__ == '__main__':
    main()
