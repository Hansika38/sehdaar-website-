import threading
import time
from datetime import datetime
from db import execute_query

ARCHIVE_INTERVAL_SECONDS = 4 * 3600  # 4 Hours in seconds
RETENTION_DAYS = 90                   # 3 Months data retention rule

def run_telemetry_archiving():
    """
    Executes telemetry data archiving:
    1. Selects records from SENSOR_REALTIME_T older than 90 days (3 Months).
    2. Inserts them into SENSOR_ARCHIVE_T.
    3. Purges archived records from SENSOR_REALTIME_T.
    """
    try:
        print(f"[{datetime.now().isoformat()}] [ARCHIVER WORKER] Starting 4-Hour Telemetry Archiving Task...")
        
        # Step 1 & 2: Copy records older than 90 days to SENSOR_ARCHIVE_T
        moved_count = execute_query("""
            INSERT INTO SENSOR_ARCHIVE_T (READING_ID, SENSOR_ID, VALUE, RAW_VALUE, RECORDED_AT)
            SELECT READING_ID, SENSOR_ID, VALUE, RAW_VALUE, RECORDED_AT
            FROM SENSOR_REALTIME_T
            WHERE RECORDED_AT < NOW() - INTERVAL %s DAY
        """, (RETENTION_DAYS,))

        # Step 3: Purge moved records from SENSOR_REALTIME_T
        purged_count = execute_query("""
            DELETE FROM SENSOR_REALTIME_T
            WHERE RECORDED_AT < NOW() - INTERVAL %s DAY
        """, (RETENTION_DAYS,))

        print(f"[{datetime.now().isoformat()}] [ARCHIVER WORKER] Completed: Moved {moved_count or 0} records to SENSOR_ARCHIVE_T, Purged {purged_count or 0} live records.")
        return {
            "success": True,
            "movedRecords": moved_count or 0,
            "purgedRecords": purged_count or 0,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] [ARCHIVER WORKER] Error during archiving: {e}")
        return {"success": False, "error": str(e)}

def _archiver_loop():
    """Background worker daemon loop running every 4 hours."""
    while True:
        try:
            run_telemetry_archiving()
        except Exception as e:
            print(f"[ARCHIVER LOOP] Exception in loop: {e}")
        time.sleep(ARCHIVE_INTERVAL_SECONDS)

def start_archiver_background_thread():
    """Starts the 4-Hour Telemetry Archiver in a background daemon thread."""
    thread = threading.Thread(target=_archiver_loop, daemon=True)
    thread.start()
    print(" [ARCHIVER WORKER] Background thread initialized (Runs every 4 hours).")
