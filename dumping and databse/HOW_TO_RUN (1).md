# FISH FARM DATA DUMPER — COMPLETE RUN GUIDE
## Step-by-Step Instructions for Testing and Production Use
### Version 2.0 | Updated to include JSON support

---

## WHAT THIS TOOL DOES IN ONE LINE

Takes your Excel / CSV / JSON files → validates every cell → maps messy
column names to DB columns automatically → inserts into MySQL safely with
full rollback on error.

---

## PART 1 — INSTALLATION (do this once)

### Step 1.1 — Check your Python version
```bash
python3 --version
```
You need Python 3.8 or higher. If not installed:
- Windows: download from python.org
- Mac: `brew install python3`
- Linux: `sudo apt install python3`

### Step 1.2 — Install required packages
```bash
pip install mysql-connector-python pandas openpyxl rapidfuzz
```

What each package does:
- `mysql-connector-python` — connects to your MySQL database
- `pandas` — reads Excel, CSV files into Python
- `openpyxl` — opens .xlsx files (pandas uses it internally)
- `rapidfuzz` — fuzzy column name matching (catches typos like "Farm Nam")

### Step 1.3 — Verify installation
```bash
python3 -c "import mysql.connector, pandas, openpyxl, rapidfuzz; print('All packages OK')"
```
If you see "All packages OK" — you are ready.

### Step 1.4 — Place the dumper file
Put `fish_farm_dumper_v2.py` in a folder. Example:
```
C:/FishFarm/tools/fish_farm_dumper_v2.py     (Windows)
/home/yourname/fishfarm/fish_farm_dumper_v2.py  (Mac/Linux)
```

---

## PART 2 — DATABASE SETUP (do this once)

### Step 2.1 — Make sure your MySQL database is running
Open MySQL Workbench or the MySQL command line and verify:
```sql
USE FISH_FARM_DB;
SHOW TABLES;
```
You should see your 25+ tables listed.

### Step 2.2 — Test connection from Python
```bash
python3 -c "
import mysql.connector
conn = mysql.connector.connect(
    host='localhost',
    port=3306,
    user='root',
    password='YOUR_PASSWORD_HERE',
    database='FISH_FARM_DB'
)
print('Connected OK:', conn.server_info)
conn.close()
"
```
Replace YOUR_PASSWORD_HERE with your actual MySQL password.
If this works — your connection is ready.

---

## PART 3 — YOUR FIRST DRY RUN (safest way to start)

A dry run does EVERYTHING — reads the file, validates every cell, checks
FKs against the DB — but writes NOTHING to the database. Always run dry
first.

### Step 3.1 — Dump an Excel file (dry run)
```bash
python3 fish_farm_dumper_v2.py \
    --input pond_data.xlsx \
    --table POND_T \
    --mode dry-run \
    --db-host localhost \
    --db-user root \
    --db-password YOUR_PASSWORD \
    --db-name FISH_FARM_DB \
    --verbose
```

### Step 3.2 — Dump a JSON file (dry run)
```bash
python3 fish_farm_dumper_v2.py \
    --input sensor_readings.json \
    --table SENSOR_REALTIME_T \
    --mode dry-run \
    --db-host localhost \
    --db-user root \
    --db-password YOUR_PASSWORD \
    --db-name FISH_FARM_DB
```

### Step 3.3 — Dump a CSV file (dry run)
```bash
python3 fish_farm_dumper_v2.py \
    --input fish_data.csv \
    --table FISH_T \
    --mode dry-run \
    --db-password YOUR_PASSWORD
```

### Step 3.4 — Read the dry run output
After the dry run you will see something like:
```
2024-07-15 [INFO] === Dumping pond_data.xlsx -> POND_T (mode=dry-run) ===
2024-07-15 [INFO] Excel: loaded 12 rows × 9 cols from 'pond_data.xlsx'
2024-07-15 [WARNING] Unmapped source columns in POND_T (ignored): ['Extra Column']
2024-07-15 [INFO] Result: {
  "file": "pond_data.xlsx",
  "table": "POND_T",
  "total": 12,
  "inserted": 10,
  "duplicates_skipped": 1,
  "validation_errors": 1,
  "insert_failures": 0
}
```

Check `dump_output/` folder for:
- `POND_T_pond_data_validation_errors.csv` — rows that failed (with exact reason)
- `POND_T_pond_data_insert_failures.csv` — rows MySQL rejected

Open the errors CSV and fix the source data, then dry-run again.

---

## PART 4 — REAL INSERT (after dry run passes)

### Step 4.1 — Execute the insert
Just change `--mode dry-run` to `--mode execute`:
```bash
python3 fish_farm_dumper_v2.py \
    --input pond_data.xlsx \
    --table POND_T \
    --mode execute \
    --db-host localhost \
    --db-user root \
    --db-password YOUR_PASSWORD \
    --db-name FISH_FARM_DB
```

### Step 4.2 — Safe to re-run (idempotent)
If you run the same file twice, existing rows are SKIPPED by default.
No duplicates will be created. This is the default `--on-duplicate skip` behavior.

To overwrite existing rows instead:
```bash
python3 fish_farm_dumper_v2.py --input pond_data.xlsx --table POND_T \
    --mode execute --on-duplicate upsert --db-password YOUR_PASSWORD
```

---

## PART 5 — SPECIFIC USE CASES

### 5.1 — Excel file with multiple sheets
If your Excel file has "Fish Data" on Sheet2:
```bash
python3 fish_farm_dumper_v2.py \
    --input farm_records.xlsx \
    --sheet "Fish Data" \
    --table FISH_T \
    --mode dry-run \
    --db-password YOUR_PASSWORD
```

### 5.2 — JSON from IoT sensor device
Your sensor device exports JSON like:
```json
{"sensors": [{"sensor_id": 1, "value": 6.83, "recorded_at": "2024-07-15 08:00:00"}]}
```
Run:
```bash
python3 fish_farm_dumper_v2.py \
    --input sensor_export_2024_07_15.json \
    --table SENSOR_REALTIME_T \
    --mode execute \
    --db-password YOUR_PASSWORD
```
The dumper automatically finds the `sensors` list inside the JSON.

### 5.3 — File with missing required columns (use --defaults)
Your staff Excel is missing CREATED_BY and ENABLED columns:
```bash
python3 fish_farm_dumper_v2.py \
    --input staff_list.xlsx \
    --table STAFF_T \
    --mode execute \
    --defaults '{"CREATED_BY": 1, "ENABLED": 1, "CREATED_ON": "NOW"}' \
    --db-password YOUR_PASSWORD
```
`"CREATED_ON": "NOW"` automatically uses the current timestamp.

### 5.4 — Dump a whole folder at once
Put all your files in one folder. The tool guesses the table from the filename:
- `fish_data.xlsx` → FISH_T
- `pond_export.csv` → POND_T
- `sensor_readings.json` → SENSOR_REALTIME_T
- `staff_2024.xlsx` → STAFF_T

Then run:
```bash
python3 fish_farm_dumper_v2.py \
    --input ./exports/ \
    --mode execute \
    --db-password YOUR_PASSWORD
```

### 5.5 — Column name doesn't match? Use --interactive mode
When a column cannot be auto-matched, the tool will ask you:
```bash
python3 fish_farm_dumper_v2.py \
    --input weird_export.xlsx \
    --table POND_T \
    --interactive \
    --db-password YOUR_PASSWORD
```
It will show:
```
[POND_T] Could not confidently map source column 'Water Body Area'.
  1. AREA_ACRE
  2. DEPTH_METERS
  3. CURRENT_FISH_COUNT
  s. skip this column (drop it)
Pick a number, type the exact DB column name, or 's' to skip: 1
```
Your choice is SAVED to `column_map_overrides.json`. Next time the same
file comes in with "Water Body Area", it maps instantly without asking.

### 5.6 — No database connection? Generate SQL file instead
Step 1 (run once on a machine that CAN reach the DB):
```bash
python3 fish_farm_dumper_v2.py \
    --export-schema-cache schema_cache.json \
    --db-host 192.168.1.10 \
    --db-password YOUR_PASSWORD
```

Step 2 (run anywhere, no DB needed):
```bash
python3 fish_farm_dumper_v2.py \
    --input pond_data.xlsx \
    --table POND_T \
    --mode sql-file \
    --schema-cache schema_cache.json
```
This generates `dump_output/POND_T_pond_data.sql` — copy this file to the
server and run:
```bash
mysql -u root -p FISH_FARM_DB < dump_output/POND_T_pond_data.sql
```

---

## PART 6 — WINDOWS USERS (command prompt vs PowerShell)

On Windows, use this format instead (replace backslash line-breaks with ^):
```cmd
python fish_farm_dumper_v2.py ^
    --input pond_data.xlsx ^
    --table POND_T ^
    --mode dry-run ^
    --db-host localhost ^
    --db-user root ^
    --db-password YOUR_PASSWORD ^
    --db-name FISH_FARM_DB
```

Or use PowerShell with backtick for line continuation:
```powershell
python fish_farm_dumper_v2.py `
    --input pond_data.xlsx `
    --table POND_T `
    --mode dry-run `
    --db-password YOUR_PASSWORD
```

---

## PART 7 — TESTING WITHOUT A DATABASE

Run the offline unit tests (no MySQL needed):
```bash
python3 test_offline.py -v
```
Expected output:
```
test_bad_fk_quarantines_row_with_clear_reason ... ok
test_bad_int_raises ... ok
test_blank_and_none_become_none ... ok
...
Ran 33 tests in 0.XXXs
OK
```
If all 33 tests pass — the engine is working correctly.

To test JSON loading specifically:
```bash
python3 -c "
from pathlib import Path
from fish_farm_dumper_v2 import load_source_rows

# Test 1: plain array JSON
rows = load_source_rows(Path('sample_data/fish_records.json'))
print(f'Fish JSON: {len(rows)} rows, keys: {list(rows[0].keys())[:4]}')

# Test 2: wrapped JSON (sensors key)
rows = load_source_rows(Path('sample_data/sensor_readings.json'))
print(f'Sensor JSON: {len(rows)} rows, keys: {list(rows[0].keys())}')

# Test 3: messy CSV headers
rows = load_source_rows(Path('sample_data/pond_messy_headers.csv'))
print(f'Pond CSV: {len(rows)} rows, headers: {list(rows[0].keys())}')
"
```

---

## PART 8 — COMPLETE ARGUMENT REFERENCE

| Argument | What it does | Example |
|---|---|---|
| `--input` | File or folder to load | `--input pond.xlsx` |
| `--table` | Target DB table | `--table POND_T` |
| `--sheet` | Excel sheet name | `--sheet "Sheet2"` |
| `--mode` | dry-run / execute / sql-file | `--mode dry-run` |
| `--on-duplicate` | skip / upsert / error | `--on-duplicate skip` |
| `--defaults` | JSON fallback values | `--defaults '{"ENABLED":1}'` |
| `--interactive` | Prompt for unmatched cols | `--interactive` |
| `--fuzzy-threshold` | Matching sensitivity 0-100 | `--fuzzy-threshold 80` |
| `--batch-size` | Rows per transaction | `--batch-size 500` |
| `--output-dir` | Where to save reports | `--output-dir ./output` |
| `--overrides-file` | Saved column mappings | `--overrides-file map.json` |
| `--schema-cache` | Offline schema snapshot | `--schema-cache schema.json` |
| `--export-schema-cache` | Dump schema to JSON | `--export-schema-cache s.json` |
| `--db-host` | MySQL host | `--db-host localhost` |
| `--db-port` | MySQL port | `--db-port 3306` |
| `--db-user` | MySQL username | `--db-user root` |
| `--db-password` | MySQL password | `--db-password secret` |
| `--db-name` | Database name | `--db-name FISH_FARM_DB` |
| `-v` / `--verbose` | Show debug-level logs | `-v` |

---

## PART 9 — WHAT HAPPENS IF SOMETHING GOES WRONG

### "Table X does not exist in the schema"
→ The table name is wrong, or the table has not been created yet.
→ Check spelling. Run your schema SQL file to create the table first.

### "Could not infer target table for 'myfile.xlsx'"
→ Your filename does not match any known table hint.
→ Add `--table POND_T` explicitly to the command.

### "FARM_ID=999 does not exist in FARM_T.FARM_ID"
→ Your Excel has FARM_ID=999 but no farm with ID 999 exists in the DB.
→ Insert the farm first, then dump the ponds.
→ Or use `"Pond A"` as the value — the tool resolves names to IDs automatically.

### "Missing required value for 'POND_NAME' (NOT NULL, no default)"
→ A row has an empty POND_NAME cell.
→ Fix the source file or add a default: `--defaults '{"POND_NAME": "Unknown"}'`

### Import order matters (FK dependency order)
Always dump tables in this order:
```
1. LOGIN_ROLE_T     (no dependencies)
2. LOGIN_T          (needs LOGIN_ROLE_T)
3. USER_T           (needs LOGIN_T)
4. FARM_T           (needs USER_T)
5. POND_T           (needs FARM_T)
6. FISH_SPECIES_T   (no dependencies)
7. FISH_T           (needs POND_T + FISH_SPECIES_T)
8. STAFF_T          (needs FARM_T)
9. DEVICE_T         (needs POND_T)
10. SENSOR_TYPE_T   (no dependencies)
11. SENSOR_AREA_T   (no dependencies)
12. SENSOR_REF_T    (needs DEVICE_T + SENSOR_TYPE_T + SENSOR_AREA_T)
13. SENSOR_REALTIME_T  (needs SENSOR_REF_T)
14. MEDICAL_RECORD_T   (needs POND_T)
15. VISITOR_LOG_T      (needs FARM_T)
16. FEEDBACK_T         (needs FARM_T)
```

---

## PART 10 — QUICK CHEAT SHEET

```bash
# Install once
pip install mysql-connector-python pandas openpyxl rapidfuzz

# Always dry-run first
python3 fish_farm_dumper_v2.py --input myfile.xlsx --table POND_T \
    --mode dry-run --db-password secret

# Then execute
python3 fish_farm_dumper_v2.py --input myfile.xlsx --table POND_T \
    --mode execute --db-password secret

# JSON sensor data
python3 fish_farm_dumper_v2.py --input sensors.json \
    --table SENSOR_REALTIME_T --mode execute --db-password secret

# Excel specific sheet
python3 fish_farm_dumper_v2.py --input farm_data.xlsx \
    --sheet "Pond List" --table POND_T --mode execute --db-password secret

# Whole folder
python3 fish_farm_dumper_v2.py --input ./exports/ \
    --mode execute --db-password secret

# With missing columns filled
python3 fish_farm_dumper_v2.py --input staff.xlsx --table STAFF_T \
    --defaults '{"CREATED_BY":1,"ENABLED":1,"CREATED_ON":"NOW"}' \
    --mode execute --db-password secret

# Run tests (no DB needed)
python3 test_offline.py -v
```
