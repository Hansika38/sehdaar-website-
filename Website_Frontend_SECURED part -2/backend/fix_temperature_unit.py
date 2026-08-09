"""
One-off fix script: repairs the corrupted Temperature UNIT value
("??C" -> "°C") in SENSOR_TYPE_T.

Why this happened: the schema file always had the correct "°C" character,
but importing it via PowerShell's `Get-Content | mysql` pipe (or a
connection without utf8mb4 explicitly negotiated) mangled the multi-byte
degree symbol on the way in. Running this from Python avoids that problem
entirely, since Python source files are UTF-8 by default and this script's
DB connection now explicitly uses utf8mb4 (see the db.py fix).

Run this ONCE, after replacing db.py with the fixed version:
    python fix_temperature_unit.py
"""
from db import execute_query

def main():
    before = execute_query(
        "SELECT SENSOR_TYPE_ID, UNIT FROM SENSOR_TYPE_T WHERE SENSOR_TYPE_NAME = 'Temperature'",
        fetchall=True
    )
    print("Before fix:", before)

    execute_query(
        "UPDATE SENSOR_TYPE_T SET UNIT = %s WHERE SENSOR_TYPE_NAME = 'Temperature'",
        ('\u00b0C',)  # ° written as a Unicode escape so it can't get mangled in transit
    )

    after = execute_query(
        "SELECT SENSOR_TYPE_ID, UNIT FROM SENSOR_TYPE_T WHERE SENSOR_TYPE_NAME = 'Temperature'",
        fetchall=True
    )
    print("After fix:", after)
    print("\nDone. Refresh your frontend — Temperature readings should now show °C correctly.")

if __name__ == '__main__':
    main()
