#!/usr/bin/env python3
"""
=============================================================================
FISH FARM MANAGEMENT SYSTEM — SCALABLE DATA-DUMPING ENGINE
=============================================================================
Reads messy CSV/Excel exports (wrong column names, missing columns, extra
columns, typos) and loads them into the 29-table FISH_FARM_DB MySQL schema.

WHY THIS VERSION IS DIFFERENT FROM A HARDCODED DUMPER
-------------------------------------------------------------------------
Nothing about individual tables is hardcoded. On every run the engine reads
INFORMATION_SCHEMA live from MySQL to learn: columns, types, nullability,
defaults, ENUM/SET allowed values, primary keys, unique constraints and
foreign keys. That means:
  * A schema change (new column, new table, renamed FK) needs ZERO code
    changes here — the engine adapts automatically.
  * Onboarding a brand-new table (e.g. the upcoming BATCH table) is a
    one-line addition to TABLE_REGISTRY (just a filename hint + optional
    synonyms) — or nothing at all if you're happy relying on fuzzy matching.

WHAT THIS SOLVES THAT A NAIVE DUMPER DOESN'T
-------------------------------------------------------------------------
  1. Column name mismatches  -> normalize + synonym dict + RapidFuzz fuzzy
                                 matching, with an interactive fallback that
                                 is remembered for next time.
  2. Missing / extra columns -> resolved against the live column list;
                                 missing required columns are reported
                                 per-file instead of silently failing.
  3. Foreign-key integrity   -> every FK is validated against real values in
                                 the referenced table before insert (and can
                                 resolve human-readable names like "Pond A"
                                 to the numeric ID via NATURAL_KEY_LOOKUP).
  4. Duplicate / re-run safety -> unique constraints are read from the DB and
                                 used to skip, error, or upsert duplicates —
                                 running the same file twice is now safe.
  5. Type correctness        -> ints/decimals/dates/datetimes/ENUM/SET/
                                 booleans are coerced and validated against
                                 the column's real MySQL type.
  6. Traceable failures      -> every rejected row is written to a
                                 quarantine CSV with the exact reason,
                                 instead of crashing the whole batch.

REQUIREMENTS
-------------------------------------------------------------------------
    pip install mysql-connector-python pandas openpyxl rapidfuzz

(rapidfuzz, not fuzzywuzzy/thefuzz — MIT licensed, C++-fast, actively
maintained; thefuzz/fuzzywuzzy is the older, GPL-licensed, slower lineage.)

QUICK START
-------------------------------------------------------------------------
    # Preview only — nothing touches the DB, full validation still runs
    python fish_farm_dumper.py --input pond_export.xlsx --mode dry-run

    # Real import, skip rows that already exist (default)
    python fish_farm_dumper.py --input pond_export.xlsx --mode execute \\
        --db-host localhost --db-user root --db-password secret \\
        --db-name FISH_FARM_DB

    # Whole folder of files, table auto-detected per filename
    python fish_farm_dumper.py --input ./exports/ --mode execute

    # Can't reach the DB right now? Generate .sql to run later.
    python fish_farm_dumper.py --input pond_export.xlsx --mode sql-file

    # Unmapped columns should prompt you instead of just being dropped
    python fish_farm_dumper.py --input pond_export.xlsx --interactive
=============================================================================
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import logging
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

try:
    from rapidfuzz import fuzz, process as fuzz_process
    FUZZY_AVAILABLE = True
except ImportError:  # pragma: no cover
    FUZZY_AVAILABLE = False

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:  # pragma: no cover
    mysql = None

    class MySQLError(Exception):
        pass


# =============================================================================
# 1. CONFIGURATION
# =============================================================================

DEFAULT_DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "FISH_FARM_DB",
}

DEFAULT_OUTPUT_DIR = Path("./dump_output")
DEFAULT_OVERRIDES_FILE = Path("./column_map_overrides.json")

DEFAULT_BATCH_SIZE = 500
DEFAULT_FUZZY_THRESHOLD = 85   # 0-100 RapidFuzz score to auto-accept a match
FUZZY_LEARN_THRESHOLD = 92     # score above which a fuzzy match is persisted
                                # to overrides without asking again. Note:
                                # RapidFuzz's WRatio tops out well under 100
                                # for even a single-character typo on short
                                # column names (~94 for one edit on an
                                # 8-char name), so keep this below ~95 or
                                # almost nothing will ever get auto-learned.

# ---------------------------------------------------------------------------
# DEFAULT_COLUMN_VALUES — sensible defaults for columns that are NOT NULL but
# rarely present in source files. These fire automatically — no --defaults
# flag needed from the user. User-supplied --defaults override these.
# ---------------------------------------------------------------------------
DEFAULT_COLUMN_VALUES: Dict[str, Any] = {
    "ENABLED": 1,
    "CREATED_ON": "NOW",
    "CREATED_BY": 1,
    "UPDATED_ON": "NOW",
    "UPDATED_BY": 1,
}

# ---------------------------------------------------------------------------
# TABLE_REGISTRY — the ONLY place you touch to onboard a new table (e.g. the
# upcoming BATCH table). Columns, types, PK, FKs and unique keys are all
# discovered live from INFORMATION_SCHEMA, so this registry only carries the
# two things a database can't tell us:
#   * file_hints  -> which source filenames should auto-route to this table
#   * synonyms    -> known human typos/abbreviations to trust immediately,
#                    instead of relying on fuzzy matching every time
# A table with NO entry here still works fine — it just relies purely on
# --table plus introspection + fuzzy matching.
# ---------------------------------------------------------------------------
TABLE_REGISTRY: Dict[str, dict] = {
    "FARM_T": {
        "file_hints": ["farm"],
        "synonyms": {
            "FARM_NAME": ["farm nam", "farm_nm", "name of farm"],
            "TOTAL_AREA_ACRE": ["area", "total area", "acreage"],
            "LICENCE_NUMBER": ["license number", "license no", "licence no"],
        },
    },
    "POND_T": {
        "file_hints": ["pond"],
        "synonyms": {
            "POND_NAME": ["pond nam", "tank name", "pond no"],
            "AREA_ACRE": ["area", "pond area"],
            "DEPTH_METERS": ["depth", "depth m", "depth(m)", "depth_m"],
            "CURRENT_FISH_COUNT": ["fish count", "stock count"],
        },
    },
    "FISH_SPECIES_T": {
        "file_hints": ["species"],
        "synonyms": {
            "COMMON_NAME": ["species name", "species"],
            "OPTIMAL_DO_MIN": ["do min", "d.o.", "dissolved oxygen min"],
            "OPTIMAL_TEMP_MIN": ["temp min", "temp_c min", "min temp"],
            "OPTIMAL_TEMP_MAX": ["temp max", "temp_c max", "max temp"],
        },
    },
    "FISH_T": {
        "file_hints": ["fish"],
        "synonyms": {
            "TAG_ID": ["tag", "rfid", "tag no"],
            "DATE_OF_INTRODUCTION": ["intro date", "doi"],
        },
    },
    "STAFF_T": {"file_hints": ["staff", "employee"], "synonyms": {}},
    "DEVICE_T": {"file_hints": ["device", "gateway"], "synonyms": {}},
    "JOB_T": {"file_hints": ["job"], "synonyms": {}},
    "HOUSEKEEPING_T": {"file_hints": ["housekeeping", "task"], "synonyms": {}},
    "SENSOR_REALTIME_T": {
        "file_hints": ["sensor", "reading", "realtime", "iot", "telemetry"],
        "synonyms": {
            "SENSOR_ID":   ["sensor", "sensor_id", "sensorid", "probe_id"],
            "VALUE":       ["reading", "value", "val", "measurement", "data"],
            "RAW_VALUE":   ["raw", "raw_value", "rawdata", "raw_data"],
            "RECORDED_AT": ["timestamp", "time", "datetime", "recorded_at",
                            "ts", "created_at", "event_time"],
        },
    },
    "MEDICAL_RECORD_T": {
        "file_hints": ["medical", "health", "treatment", "vet"],
        "synonyms": {
            "CONDITION_OBSERVED": ["condition", "symptoms", "observation", "problem"],
            "WITHDRAWAL_PERIOD_END": ["withdrawal", "safe_harvest_date", "withdrawal_end"],
        },
    },
    "VISITOR_LOG_T": {
        "file_hints": ["visitor", "visit", "guest"],
        "synonyms": {
            "VISITOR_NAME": ["visitor", "name", "guest_name"],
            "VISIT_DATE":   ["date", "visit_date", "visit date"],
        },
    },
    # ── BATCH_T ────────────────────────────────────────────────────────────────
    # Schema: BATCH_ID (PK AI), SPECIES_ID (FK FISH_SPECIES_T), POND_ID (FK POND_T),
    #         BATCH_DATE (DATE NOT NULL), QUANTITY (INT NOT NULL DEFAULT 0),
    #         BATCH_STATUS ENUM('OPEN','CLOSED') DEFAULT 'OPEN',
    #         NOTES TEXT, ENABLED TINYINT DEFAULT 1,
    #         CREATED_ON, CREATED_BY, UPDATED_ON, UPDATED_BY
    # UNIQUE KEY: (SPECIES_ID, POND_ID, BATCH_DATE) — one-day aggregation rule.
    # Owner / role derived via POND → FARM → USER → LOGIN → LOGIN_ROLE chain.
    # No separate SUPPLIER_ID / CONSUMER_ID columns in this table.
    # ──────────────────────────────────────────────────────────────────────────
    "BATCH_T": {
        "file_hints": ["batch", "fingerling", "fingerlings", "batch_t"],
        "synonyms": {
            # SPECIES_ID — many ways to express this in source files
            "SPECIES_ID":    ["species", "fish_species", "fish species",
                              "fish type", "type of fish", "species id",
                              "fishtype"],
            # POND_ID — pond references
            "POND_ID":       ["pond", "pond no", "pond number", "pond_no",
                              "target pond", "destination pond"],
            # BATCH_DATE — the aggregation day
            "BATCH_DATE":    ["date", "batch date", "delivery date",
                              "dispatch date", "supply date", "day"],
            # QUANTITY — fingerling count
            "QUANTITY":      ["count", "qty", "fingerling count",
                              "number of fingerlings", "total count",
                              "no of fish", "fingerlings", "total_qty"],
            # BATCH_STATUS — usually OPEN or CLOSED
            "BATCH_STATUS":  ["status", "batch_status", "state"],
            # NOTES
            "NOTES":         ["remarks", "note", "comment", "comments",
                              "description"],
        },
    },
    # ── TABLES BELOW ADDED FOR FULL AUTO-DETECT COVERAGE ───────────────────
    "LOGIN_ROLE_T":        {"file_hints": ["login_role", "role", "roles"], "synonyms": {}},
    "LOGIN_T":             {"file_hints": ["login", "credential", "credentials"], "synonyms": {}},
    "USER_T":              {"file_hints": ["user", "farmer", "profile", "supplier"], "synonyms": {}},
    "POND_LEASE_T":        {"file_hints": ["lease", "pond_lease"], "synonyms": {}},
    "POND_PUBLIC_PERMIT_T":{"file_hints": ["permit", "pond_permit", "public_permit"], "synonyms": {}},
    "FISH_REPORT_T":       {"file_hints": ["fish_report", "report", "weekly_report"], "synonyms": {}},
    "SENSOR_AREA_T":       {"file_hints": ["sensor_area", "area"], "synonyms": {}},
    "SENSOR_TYPE_T":       {"file_hints": ["sensor_type"], "synonyms": {}},
    "SENSOR_REF_T":        {"file_hints": ["sensor_ref", "sensor_probe", "probe"], "synonyms": {}},
    "SENSOR_ARCHIVE_T":    {"file_hints": ["sensor_archive", "archive"], "synonyms": {}},
    "SENSOR_ALERT_T":      {"file_hints": ["sensor_alert", "alert_threshold"], "synonyms": {}},
    "SENSOR_INCIDENT_T":   {"file_hints": ["sensor_incident", "incident", "breach"], "synonyms": {}},
    "FEEDBACK_T":          {"file_hints": ["feedback"], "synonyms": {}},
    "AUDIT_LOG_T":         {"file_hints": ["audit", "audit_log"], "synonyms": {}},
    "LOGIN_LOG_T":         {"file_hints": ["login_log"], "synonyms": {}},
    "SYSTEM_LOG_T":        {"file_hints": ["system_log", "syslog"], "synonyms": {}},
    "APP_SETTING_T":       {"file_hints": ["app_setting", "setting", "config"], "synonyms": {}},
    "DEVICE_SETTING_T":    {"file_hints": ["device_setting"], "synonyms": {}},
}

# ---------------------------------------------------------------------------
# NATURAL_KEY_LOOKUP — lets source files reference human-readable names
# ("Pond A", "Nile Tilapia") instead of raw FK integers. For each table,
# name the column a human would recognise; the FK resolver translates it to
# the numeric ID automatically (with fuzzy fallback for near-miss spelling).
# ---------------------------------------------------------------------------
NATURAL_KEY_LOOKUP: Dict[str, str] = {
    "LOGIN_ROLE_T":    "ROLE_NAME",
    "FARM_T":          "FARM_NAME",
    "POND_T":          "POND_NAME",
    "FISH_SPECIES_T":  "COMMON_NAME",
    "JOB_T":           "JOB_NAME",
    "DEVICE_T":        "FACTORY_ID",
    # BATCH_T FKs — lets source files say "Nile Tilapia" or "Pond A"
    # instead of numeric IDs. The FK resolver will translate them.
    # (FISH_SPECIES_T and POND_T already in the lookup above, so BATCH_T
    #  FK columns SPECIES_ID and POND_ID automatically benefit.)
}


# =============================================================================
# 2. SMALL HELPERS
# =============================================================================

def normalize_col_name(name: Any) -> str:
    """Collapse a human-typed column header down to a comparable key.
    'Farm Nam', 'farm_nm', 'FARM  NAME' -> 'farmname' / 'farmnm'
    Aggressive normalization first, RapidFuzz handles the rest (typos).
    """
    if name is None:
        return ""
    s = str(name).strip().lower()
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def load_overrides(path: Path) -> Dict[str, Dict[str, str]]:
    if path.exists():
        return json.loads(path.read_text())
    return {}


def save_overrides(path: Path, overrides: Dict[str, Dict[str, str]]) -> None:
    path.write_text(json.dumps(overrides, indent=2, sort_keys=True))


class CoercionError(Exception):
    """Raised when a raw source value cannot be safely converted to the
    target column's MySQL type."""


# =============================================================================
# 3. SCHEMA INTROSPECTION
# =============================================================================

@dataclass
class ColumnDef:
    name: str
    data_type: str                 # normalized lower-case base type
    is_nullable: bool
    default: Any
    is_auto_increment: bool
    max_length: Optional[int]
    enum_values: List[str] = field(default_factory=list)


class SchemaIntrospector:
    """Reads live table structure from INFORMATION_SCHEMA so the dumper
    never needs a single hardcoded column list. Point it at a new or changed
    table and it adapts automatically — this is what makes the engine scale
    to all 29+ tables (and any future ones) without per-table code."""

    def __init__(self, conn, database: str):
        self.conn = conn
        self.database = database
        self._columns_cache: Dict[str, Dict[str, ColumnDef]] = {}
        self._pk_cache: Dict[str, List[str]] = {}
        self._unique_cache: Dict[str, List[List[str]]] = {}
        self._fk_cache: Dict[str, List[Tuple[str, str, str]]] = {}

    # -- public, cached accessors -------------------------------------------------
    def columns(self, table: str) -> Dict[str, ColumnDef]:
        if table not in self._columns_cache:
            self._columns_cache[table] = self._load_columns(table)
        return self._columns_cache[table]

    def primary_key(self, table: str) -> List[str]:
        if table not in self._pk_cache:
            self._pk_cache[table] = self._load_pk(table)
        return self._pk_cache[table]

    def unique_keys(self, table: str) -> List[List[str]]:
        if table not in self._unique_cache:
            self._unique_cache[table] = self._load_unique_keys(table)
        return self._unique_cache[table]

    def foreign_keys(self, table: str) -> List[Tuple[str, str, str]]:
        """List of (column, referenced_table, referenced_column)."""
        if table not in self._fk_cache:
            self._fk_cache[table] = self._load_fks(table)
        return self._fk_cache[table]

    def table_exists(self, table: str) -> bool:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA=%s AND LOWER(TABLE_NAME)=LOWER(%s)",
            (self.database, table),
        )
        found = cur.fetchone() is not None
        cur.close()
        return found

    # -- loaders --------------------------------------------------------------
    def _load_columns(self, table: str) -> Dict[str, ColumnDef]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COLUMN_NAME, DATA_TYPE, COLUMN_TYPE, IS_NULLABLE,
                      COLUMN_DEFAULT, EXTRA, CHARACTER_MAXIMUM_LENGTH
               FROM INFORMATION_SCHEMA.COLUMNS
               WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
               ORDER BY ORDINAL_POSITION""",
            (self.database, table),
        )
        rows = cur.fetchall()
        cur.close()
        if not rows:
            raise ValueError(
                f"Table '{table}' not found in schema '{self.database}' "
                f"(check spelling, or it genuinely doesn't exist yet — "
                f"create it in MySQL first, the dumper needs nothing else)."
            )
        cols: Dict[str, ColumnDef] = {}
        for name, data_type, column_type, is_nullable, default, extra, max_len in rows:
            enum_values: List[str] = []
            if data_type in ("enum", "set"):
                enum_values = re.findall(r"'((?:[^'\\]|\\.)*)'", column_type)
            cols[name] = ColumnDef(
                name=name,
                data_type=data_type,
                is_nullable=(is_nullable == "YES"),
                default=default,
                is_auto_increment=("auto_increment" in (extra or "")),
                max_length=max_len,
                enum_values=enum_values,
            )
        return cols

    def _load_pk(self, table: str) -> List[str]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
               WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
                 AND CONSTRAINT_NAME='PRIMARY'
               ORDER BY ORDINAL_POSITION""",
            (self.database, table),
        )
        pk = [r[0] for r in cur.fetchall()]
        cur.close()
        return pk

    def _load_unique_keys(self, table: str) -> List[List[str]]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT INDEX_NAME, COLUMN_NAME FROM INFORMATION_SCHEMA.STATISTICS
               WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND NON_UNIQUE=0
                 AND INDEX_NAME <> 'PRIMARY'
               ORDER BY INDEX_NAME, SEQ_IN_INDEX""",
            (self.database, table),
        )
        groups: Dict[str, List[str]] = {}
        for index_name, column_name in cur.fetchall():
            groups.setdefault(index_name, []).append(column_name)
        cur.close()
        return list(groups.values())

    def _load_fks(self, table: str) -> List[Tuple[str, str, str]]:
        cur = self.conn.cursor()
        cur.execute(
            """SELECT COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
               FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
               WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s
                 AND REFERENCED_TABLE_NAME IS NOT NULL""",
            (self.database, table),
        )
        fks = [(c, rt, rc) for c, rt, rc in cur.fetchall()]
        cur.close()
        return fks

    # -- offline snapshot support ------------------------------------------------
    def export_cache(self, path: Path) -> None:
        """Snapshot everything introspected so far to JSON, so --mode sql-file
        can run later without a live DB connection (e.g. build the .sql file
        on your laptop from a snapshot taken while on the office network,
        then run the .sql on the server)."""
        data = {
            "columns": {
                t: {c: vars(cd) for c, cd in cols.items()}
                for t, cols in self._columns_cache.items()
            },
            "primary_keys": self._pk_cache,
            "unique_keys": self._unique_cache,
            "foreign_keys": self._fk_cache,
        }
        path.write_text(json.dumps(data, indent=2, default=str))

    @classmethod
    def from_cache(cls, path: Path) -> "OfflineSchemaIntrospector":
        return OfflineSchemaIntrospector(json.loads(path.read_text()))


class OfflineSchemaIntrospector:
    """Same interface as SchemaIntrospector but backed by a JSON snapshot
    instead of a live connection. Used for --mode sql-file when no DB is
    reachable. NOTE: cannot validate that FK/unique *values* actually exist,
    and cannot resolve natural-key text (e.g. 'Pond A') to an ID — only
    structural shape (columns/types) is checked offline. Source files used
    offline must supply raw numeric FK IDs."""

    def __init__(self, data: dict):
        self._data = data
        self._table_map = {k.lower(): k for k in data.get("columns", {})}

    def _canon(self, table: str) -> str:
        return self._table_map.get(table.lower(), table)

    def columns(self, table: str) -> Dict[str, ColumnDef]:
        canon = self._canon(table)
        raw = self._data["columns"].get(canon)
        if raw is None:
            raise ValueError(f"Table '{table}' is not in the schema cache.")
        return {c: ColumnDef(**cd) for c, cd in raw.items()}

    def primary_key(self, table: str) -> List[str]:
        return self._data["primary_keys"].get(self._canon(table), [])

    def unique_keys(self, table: str) -> List[List[str]]:
        return self._data["unique_keys"].get(self._canon(table), [])

    def foreign_keys(self, table: str) -> List[Tuple[str, str, str]]:
        return [tuple(x) for x in self._data["foreign_keys"].get(self._canon(table), [])]

    def table_exists(self, table: str) -> bool:
        return table.lower() in self._table_map


# =============================================================================
# 4. COLUMN RESOLUTION (fuzzy matching lives here)
# =============================================================================

@dataclass
class ColumnMapping:
    source_to_target: Dict[str, str]
    unmatched_source: List[str]
    missing_target: List[str]
    method_log: Dict[str, str]


class ColumnResolver:
    """Maps whatever headers are in the source file to real DB columns.
    Resolution order: persisted manual override -> exact normalized match
    -> seeded synonym -> RapidFuzz fuzzy match -> (optional) interactive
    prompt. High-confidence fuzzy matches are auto-learned into the
    overrides file so the next run of the *same* messy export is instant
    and silent.
    """

    def __init__(
        self,
        table: str,
        target_columns: List[str],
        synonyms: Dict[str, List[str]],
        overrides: Dict[str, str],
        fuzzy_threshold: int = DEFAULT_FUZZY_THRESHOLD,
        interactive: bool = False,
    ):
        self.table = table
        self.target_columns = target_columns
        self.fuzzy_threshold = fuzzy_threshold
        self.interactive = interactive
        self.overrides = overrides  # normalized_source -> target_col (mutated in place)

        self._norm_targets = {normalize_col_name(t): t for t in target_columns}
        self._synonym_lookup: Dict[str, str] = {}
        for target, aliases in synonyms.items():
            for alias in aliases:
                self._synonym_lookup[normalize_col_name(alias)] = target

    def resolve(self, source_columns: List[str]) -> ColumnMapping:
        mapping: Dict[str, str] = {}
        method_log: Dict[str, str] = {}
        unmatched: List[str] = []
        used_targets: set = set()

        for src in source_columns:
            norm_src = normalize_col_name(src)
            target: Optional[str] = None
            method: Optional[str] = None

            if norm_src in self.overrides and self.overrides[norm_src] not in used_targets:
                target, method = self.overrides[norm_src], "override"
            elif norm_src in self._norm_targets and self._norm_targets[norm_src] not in used_targets:
                target, method = self._norm_targets[norm_src], "exact"
            elif norm_src in self._synonym_lookup and self._synonym_lookup[norm_src] not in used_targets:
                target, method = self._synonym_lookup[norm_src], "synonym"
            elif FUZZY_AVAILABLE:
                remaining_norm = {
                    normalize_col_name(t): t for t in self.target_columns if t not in used_targets
                }
                if remaining_norm:
                    result = fuzz_process.extractOne(
                        norm_src, list(remaining_norm.keys()),
                        scorer=fuzz.WRatio, score_cutoff=self.fuzzy_threshold,
                    )
                    if result:
                        matched_norm, score, _ = result
                        target = remaining_norm[matched_norm]
                        method = f"fuzzy({score:.0f})"
                        if score >= FUZZY_LEARN_THRESHOLD:
                            self.overrides[norm_src] = target

            if target is None and self.interactive:
                target = self._prompt_manual(src)
                if target:
                    method = "manual"
                    self.overrides[norm_src] = target

            if target:
                mapping[src] = target
                method_log[target] = method or "?"
                used_targets.add(target)
            else:
                unmatched.append(src)

        missing_target = [t for t in self.target_columns if t not in used_targets]
        return ColumnMapping(mapping, unmatched, missing_target, method_log)

    def _prompt_manual(self, src: str) -> Optional[str]:
        suggestions: List[str] = []
        if FUZZY_AVAILABLE:
            top = fuzz_process.extract(
                normalize_col_name(src),
                {t: normalize_col_name(t) for t in self.target_columns},
                scorer=fuzz.WRatio, limit=5,
            )
            suggestions = [t for t, *_ in top]
        print(f"\n[{self.table}] Could not confidently map source column '{src}'.")
        if suggestions:
            for i, s in enumerate(suggestions, start=1):
                print(f"  {i}. {s}")
        print("  s. skip this column (drop it)")
        choice = input("Pick a number, type the exact DB column name, or 's' to skip: ").strip()
        if choice.lower() == "s" or choice == "":
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(suggestions):
            return suggestions[int(choice) - 1]
        if choice in self.target_columns:
            return choice
        print(f"  '{choice}' is not a recognised column — skipping '{src}'.")
        return None


# =============================================================================
# 5. TYPE COERCION
# =============================================================================

class TypeCoercer:
    BOOL_TRUE = {"1", "true", "yes", "y", "t"}
    BOOL_FALSE = {"0", "false", "no", "n", "f"}

    def __init__(self, columns: Dict[str, ColumnDef]):
        self.columns = columns

    def coerce(self, target_col: str, raw_value: Any) -> Any:
        col = self.columns[target_col]
        if raw_value is None:
            return None
        if isinstance(raw_value, float) and pd.isna(raw_value):
            return None
        text = str(raw_value).strip()
        if text == "":
            return None

        dt = col.data_type

        if dt in ("int", "smallint", "mediumint", "bigint"):
            try:
                return int(float(text))  # handles spreadsheet "12.0" style ints
            except ValueError:
                raise CoercionError(f"'{text}' is not a valid integer for {target_col}")

        if dt == "tinyint":
            low = text.lower()
            if low in self.BOOL_TRUE:
                return 1
            if low in self.BOOL_FALSE:
                return 0
            try:
                return int(float(text))
            except ValueError:
                raise CoercionError(f"'{text}' is not a valid tinyint/boolean for {target_col}")

        if dt in ("decimal", "float", "double"):
            try:
                return float(text.replace(",", ""))
            except ValueError:
                raise CoercionError(f"'{text}' is not a valid number for {target_col}")

        if dt == "date":
            return self._parse_date(text, target_col, "%Y-%m-%d")

        if dt in ("datetime", "timestamp"):
            return self._parse_date(text, target_col, "%Y-%m-%d %H:%M:%S")

        if dt == "enum":
            return self._match_enum(text, col.enum_values, target_col)

        if dt == "set":
            parts = re.split(r"[,;|/]", text)
            resolved = [self._match_enum(p.strip(), col.enum_values, target_col) for p in parts if p.strip()]
            return ",".join(resolved)

        # varchar / char / text / anything else -> string, truncated to fit
        if col.max_length and len(text) > col.max_length:
            logging.warning("Truncating %s from %d to %d chars", target_col, len(text), col.max_length)
            text = text[: col.max_length]
        return text

    @staticmethod
    def _parse_date(text: str, col: str, fmt: str) -> str:
        # DD/MM/YYYY first — the common convention for Indian data entry —
        # then fall back to MM/DD/YYYY for exports that used that instead.
        for dayfirst in (True, False):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ts = pd.to_datetime(text, dayfirst=dayfirst, errors="raise")
                return ts.strftime(fmt)
            except Exception:
                continue
        raise CoercionError(f"'{text}' is not a parseable date/datetime for {col}")

    @staticmethod
    def _match_enum(text: str, allowed: List[str], col: str) -> str:
        if not allowed:
            return text
        upper_map = {a.upper(): a for a in allowed}
        if text.upper() in upper_map:
            return upper_map[text.upper()]
        if FUZZY_AVAILABLE:
            result = fuzz_process.extractOne(
                text.upper(), list(upper_map.keys()), scorer=fuzz.WRatio, score_cutoff=80
            )
            if result:
                return upper_map[result[0]]
        raise CoercionError(f"'{text}' is not one of the allowed values for {col}: {allowed}")


# =============================================================================
# 6. FOREIGN-KEY VALIDATION / RESOLUTION
# =============================================================================

class ForeignKeyResolver:
    """Preloads valid primary-key values (and, where configured, a natural
    -key name->id lookup) for every table referenced by FKs on the target
    table, then validates/resolves each row's FK columns before insert.
    This is the single biggest cause of failed real-world dumps, so it is
    checked in Python before anything ever reaches MySQL."""

    def __init__(self, conn, schema, table: str):
        self.conn = conn
        self.schema = schema
        self.table = table
        self._valid_ids: Dict[str, set] = {}
        self._natural_key_map: Dict[str, Dict[str, int]] = {}
        self._load()

    def _load(self) -> None:
        if self.conn is None:
            return  # offline mode: shape-only, values can't be checked
        for column, ref_table, ref_column in self.schema.foreign_keys(self.table):
            cur = self.conn.cursor()
            cur.execute(f"SELECT `{ref_column}` FROM `{ref_table}`")
            self._valid_ids[ref_table] = {row[0] for row in cur.fetchall()}
            cur.close()

            natural_col = NATURAL_KEY_LOOKUP.get(ref_table)
            if natural_col:
                cur = self.conn.cursor()
                cur.execute(f"SELECT `{natural_col}`, `{ref_column}` FROM `{ref_table}`")
                self._natural_key_map[ref_table] = {
                    str(name).strip().lower(): pk for name, pk in cur.fetchall() if name is not None
                }
                cur.close()

    def resolve(self, column: str, ref_table: str, ref_column: str, raw_value: Any) -> Tuple[Optional[int], Optional[str]]:
        """Returns (resolved_id, error_message). error_message is None on success."""
        if raw_value is None or str(raw_value).strip() == "":
            return None, None  # nullability is enforced elsewhere

        text = str(raw_value).strip()

        # Already numeric? Validate existence (skip check entirely offline).
        try:
            candidate_id = int(float(text))
            if not self._valid_ids or candidate_id in self._valid_ids.get(ref_table, set()):
                return candidate_id, None
            return None, f"{column}={candidate_id} does not exist in {ref_table}.{ref_column}"
        except ValueError:
            pass

        # Otherwise, try resolving a human-readable name to its ID.
        lookup = self._natural_key_map.get(ref_table)
        if lookup:
            key = text.lower()
            if key in lookup:
                return lookup[key], None
            if FUZZY_AVAILABLE:
                result = fuzz_process.extractOne(key, list(lookup.keys()), scorer=fuzz.WRatio, score_cutoff=88)
                if result:
                    return lookup[result[0]], None
            return None, f"{column}='{text}' could not be matched to any {ref_table} row by name."

        if self.conn is None:
            return None, (
                f"{column}='{text}' is not numeric, and natural-key text can't be resolved "
                f"offline (--mode sql-file with no DB connection) — supply the numeric ID instead."
            )
        return None, (
            f"{column}='{text}' is not numeric and {ref_table} has no configured natural-key "
            f"lookup — add one to NATURAL_KEY_LOOKUP if you want name-based matching."
        )


# =============================================================================
# 7. DUPLICATE / IDEMPOTENCY GUARD
# =============================================================================

class DuplicateGuard:
    """Preloads existing unique-key value combinations so re-running the same
    source file doesn't create duplicate rows, and also catches duplicates
    *within* the same source file (a common real-world export problem)."""

    def __init__(self, conn, schema, table: str):
        self.table = table
        self.unique_key_sets = schema.unique_keys(table)
        self._seen: List[set] = [set() for _ in self.unique_key_sets]
        if conn is not None and self.unique_key_sets:
            for i, cols in enumerate(self.unique_key_sets):
                cur = conn.cursor()
                col_list = ", ".join(f"`{c}`" for c in cols)
                cur.execute(f"SELECT {col_list} FROM `{self.table}`")
                for row in cur.fetchall():
                    self._seen[i].add(row if len(row) > 1 else row[0])
                cur.close()

    def is_duplicate(self, row: Dict[str, Any]) -> Optional[List[str]]:
        for i, cols in enumerate(self.unique_key_sets):
            values = tuple(row.get(c) for c in cols)
            if any(v is None for v in values):
                continue  # MySQL treats NULLs as distinct in unique indexes
            key = values if len(values) > 1 else values[0]
            if key in self._seen[i]:
                return cols
        return None

    def remember(self, row: Dict[str, Any]) -> None:
        for i, cols in enumerate(self.unique_key_sets):
            values = tuple(row.get(c) for c in cols)
            if any(v is None for v in values):
                continue
            key = values if len(values) > 1 else values[0]
            self._seen[i].add(key)


# =============================================================================
# 8. ROW PROCESSING (ties coercion + FK + dedupe + required-column checks)
# =============================================================================

@dataclass
class ProcessedRow:
    row_number: int
    values: Optional[Dict[str, Any]]
    status: str  # 'ok' | 'duplicate' | 'error'
    reason: Optional[str] = None


NOW_ALIASES = {"now", "now()", "__now__"}


class RowProcessor:
    def __init__(
        self,
        table: str,
        schema,
        coercer: TypeCoercer,
        fk_resolver: ForeignKeyResolver,
        dup_guard: DuplicateGuard,
        defaults: Dict[str, Any],
        on_duplicate: str,
    ):
        self.table = table
        self.schema = schema
        self.coercer = coercer
        self.fk_resolver = fk_resolver
        self.dup_guard = dup_guard
        self.defaults = defaults
        self.on_duplicate = on_duplicate
        self.columns = schema.columns(table)
        self.fk_map = {c: (rt, rc) for c, rt, rc in schema.foreign_keys(table)}

    def process(self, row_number: int, mapped_row: Dict[str, Any]) -> ProcessedRow:
        values: Dict[str, Any] = {}
        try:
            for col_name, col in self.columns.items():
                if col.is_auto_increment:
                    continue

                raw = mapped_row.get(col_name, None)
                if (raw is None or str(raw).strip() == "") and col_name in self.defaults:
                    raw = self.defaults[col_name]
                    if isinstance(raw, str) and raw.lower() in NOW_ALIASES and col.data_type in (
                        "date", "datetime", "timestamp",
                    ):
                        raw = datetime.datetime.now()

                if col_name in self.fk_map:
                    ref_table, ref_column = self.fk_map[col_name]
                    resolved, err = self.fk_resolver.resolve(col_name, ref_table, ref_column, raw)
                    if err:
                        return ProcessedRow(row_number, None, "error", err)
                    if resolved is None and not col.is_nullable:
                        return ProcessedRow(
                            row_number, None, "error",
                            f"Missing required FK value for '{col_name}' (NOT NULL).",
                        )
                    values[col_name] = resolved
                    continue

                is_blank = raw is None or (isinstance(raw, float) and pd.isna(raw)) or str(raw).strip() == ""
                if is_blank:
                    if not col.is_nullable and col.default is None:
                        return ProcessedRow(
                            row_number, None, "error",
                            f"Missing required value for '{col_name}' (NOT NULL, no default). "
                            f"Supply it in the source file or via --defaults.",
                        )
                    values[col_name] = None
                    continue

                values[col_name] = self.coercer.coerce(col_name, raw)

            dup_cols = self.dup_guard.is_duplicate(values)
            if dup_cols:
                if self.on_duplicate == "error":
                    return ProcessedRow(row_number, None, "error", f"Duplicate on unique key {dup_cols}.")
                if self.on_duplicate == "skip":
                    return ProcessedRow(row_number, None, "duplicate", f"Skipped — duplicate on unique key {dup_cols}.")
                # 'upsert' falls through — the Inserter issues ON DUPLICATE KEY UPDATE

            self.dup_guard.remember(values)
            return ProcessedRow(row_number, values, "ok")

        except CoercionError as exc:
            return ProcessedRow(row_number, None, "error", str(exc))


# =============================================================================
# 9. INSERTION (execute / dry-run / sql-file, chunked + isolate-failing-row)
# =============================================================================

class Inserter:
    def __init__(self, conn, table: str, mode: str, batch_size: int, on_duplicate: str,
                 sql_out_path: Optional[Path] = None):
        self.conn = conn
        self.table = table
        self.mode = mode
        self.batch_size = batch_size
        self.on_duplicate = on_duplicate
        self.sql_out_path = sql_out_path
        self.inserted = 0
        self.failed_rows: List[Tuple[int, Dict[str, Any], str]] = []
        self._sql_buffer: List[str] = []

    def run(self, rows: List[ProcessedRow]) -> None:
        for i in range(0, len(rows), self.batch_size):
            self._run_chunk(rows[i:i + self.batch_size])
        if self.mode == "sql-file" and self.sql_out_path:
            self.sql_out_path.parent.mkdir(parents=True, exist_ok=True)
            self.sql_out_path.write_text("\n".join(self._sql_buffer) + "\n")

    def _run_chunk(self, chunk: List[ProcessedRow]) -> None:
        if not chunk:
            return
        columns = list(chunk[0].values.keys())
        placeholders = ", ".join(["%s"] * len(columns))
        col_list = ", ".join(f"`{c}`" for c in columns)
        sql = f"INSERT INTO `{self.table}` ({col_list}) VALUES ({placeholders})"
        if self.on_duplicate == "upsert":
            update_cols = [c for c in columns if c not in ("CREATED_ON", "CREATED_BY")]
            if update_cols:
                update_clause = ", ".join(f"`{c}`=VALUES(`{c}`)" for c in update_cols)
                sql += f" ON DUPLICATE KEY UPDATE {update_clause}"

        params = [tuple(r.values[c] for c in columns) for r in chunk]

        if self.mode == "dry-run":
            self.inserted += len(chunk)
            return

        if self.mode == "sql-file":
            for p in params:
                self._sql_buffer.append(self._render_sql(sql, p))
            self.inserted += len(chunk)
            return

        # mode == "execute"
        cur = self.conn.cursor()
        try:
            cur.executemany(sql, params)
            self.conn.commit()
            self.inserted += len(chunk)
        except MySQLError:
            self.conn.rollback()
            self._retry_row_by_row(sql, chunk, columns)
        finally:
            cur.close()

    def _retry_row_by_row(self, sql: str, chunk: List[ProcessedRow], columns: List[str]) -> None:
        """A batch failure doesn't have to lose the whole batch — isolate the
        one bad row so the other 499 in a 500-row chunk still make it in."""
        for r in chunk:
            cur = self.conn.cursor()
            try:
                cur.execute(sql, tuple(r.values[c] for c in columns))
                self.conn.commit()
                self.inserted += 1
            except MySQLError as exc:
                self.conn.rollback()
                self.failed_rows.append((r.row_number, r.values, str(exc)))
            finally:
                cur.close()

    @staticmethod
    def _render_sql(sql_template: str, values: tuple) -> str:
        def esc(v: Any) -> str:
            if v is None:
                return "NULL"
            if isinstance(v, (int, float)):
                return str(v)
            return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"

        base, _, tail = sql_template.partition(" VALUES ")
        on_dup = ""
        if " ON DUPLICATE KEY UPDATE " in tail:
            on_dup = " ON DUPLICATE KEY UPDATE " + tail.split(" ON DUPLICATE KEY UPDATE ", 1)[1]
        rendered_values = ", ".join(esc(v) for v in values)
        return f"{base} VALUES ({rendered_values}){on_dup};"


# =============================================================================
# 10. SOURCE FILE LOADING
# =============================================================================

def load_source_rows(path: Path, sheet: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Load data rows from CSV, Excel (.xlsx/.xls), or JSON files.
    Returns a list of dicts with headers exactly as typed in the source —
    column name resolution happens later in ColumnResolver.

    JSON support handles all common shapes your founder's team will produce:
      • A plain array:            [{...}, {...}]
      • Wrapped in a data key:    {"data": [{...}], "total": 100}
      • Wrapped in records key:   {"records": [{...}]}
      • Single object (one row):  {"FARM_ID": 1, "POND_NAME": "Pond A"}
      • Nested paths:             {"farm": {"ponds": [{...}]}}
      • IoT sensor dumps:         {"sensors": [{...}], "device_id": "X"}
    The loader tries common wrapper keys first, then walks one level deep
    to find the first list it can use.  If the source is a single object
    it is wrapped in a list automatically.
    """
    suffix = path.suffix.lower()

    # ── Excel ─────────────────────────────────────────────────────────────────
    if suffix in (".xlsx", ".xls", ".xlsm"):
        kwargs: dict = {"dtype": str}
        if sheet:
            kwargs["sheet_name"] = sheet
        df = pd.read_excel(path, **kwargs)
        df = df.where(pd.notnull(df), None)
        # Strip whitespace from column headers (common Excel problem)
        df.columns = [str(c).strip() for c in df.columns]
        # Drop fully empty rows (Excel adds trailing empty rows sometimes)
        df = df.dropna(how="all")
        logging.info("Excel: loaded %d rows × %d cols from '%s'%s",
                     len(df), len(df.columns), path.name,
                     f" (sheet={sheet})" if sheet else "")
        return df.to_dict(orient="records")

    # ── JSON ──────────────────────────────────────────────────────────────────
    if suffix == ".json":
        with path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        rows = _extract_json_rows(raw, path.name)

        # Flatten any nested dicts one level (e.g. {"device": {"id": 1}} -> {"device_id": 1})
        rows = [_flatten_dict(r) for r in rows]

        logging.info("JSON: loaded %d records from '%s'", len(rows), path.name)
        return rows

    # ── CSV (default) ─────────────────────────────────────────────────────────
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    df = df.where(pd.notnull(df), None)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    logging.info("CSV: loaded %d rows × %d cols from '%s'", len(df), len(df.columns), path.name)
    return df.to_dict(orient="records")


# ── JSON helpers ──────────────────────────────────────────────────────────────

_JSON_LIST_KEYS = [
    # Common REST API wrapper keys — tried in this order
    "data", "records", "rows", "items", "results", "list",
    # Domain-specific keys your IoT devices and exports will likely use
    "sensors", "readings", "fish", "farms", "ponds", "users", "staff",
    "devices", "incidents", "alerts", "batches", "species",
    "medical_records", "visitor_logs", "feedback", "housekeeping",
]


def _extract_json_rows(raw: Any, filename: str) -> List[Dict[str, Any]]:
    """
    Extract a flat list of row-dicts from any JSON shape.
    Handles: plain array, wrapped array, single object, IoT nested payloads.
    """
    # Already a list — use directly
    if isinstance(raw, list):
        if not raw:
            logging.warning("JSON file '%s' contains an empty array.", filename)
            return []
        if not isinstance(raw[0], dict):
            raise ValueError(
                f"JSON file '{filename}': top-level array contains non-object elements "
                f"(found {type(raw[0]).__name__}). Expected an array of objects."
            )
        return raw

    if not isinstance(raw, dict):
        raise ValueError(
            f"JSON file '{filename}': expected an object or array at top level, "
            f"got {type(raw).__name__}."
        )

    # Try known wrapper keys
    for key in _JSON_LIST_KEYS:
        if key in raw and isinstance(raw[key], list):
            logging.info("JSON '%s': using data under key '%s'.", filename, key)
            return [r for r in raw[key] if isinstance(r, dict)]

    # Walk one level deep — find the first list value
    for key, val in raw.items():
        if isinstance(val, list) and val and isinstance(val[0], dict):
            logging.info(
                "JSON '%s': no standard wrapper key found; using first list "
                "found under key '%s'.", filename, key
            )
            return val

    # Single object — treat as one row
    logging.info(
        "JSON '%s': no list found — treating the entire object as a single row.", filename
    )
    return [raw]


def _flatten_dict(d: dict, sep: str = "_", prefix: str = "") -> dict:
    """
    Shallow one-level flatten: {"device": {"id": 1, "name": "X"}} becomes
    {"device_id": 1, "device_name": "X"}.
    Leaves already-flat values and lists untouched so we don't destroy
    multi-value sensor payloads.
    Only flattens one level — deep nesting is left as JSON strings so the
    dumper can still see the original structure in quarantine reports.
    """
    out: dict = {}
    for k, v in d.items():
        full_key = f"{prefix}{sep}{k}" if prefix else k
        if isinstance(v, dict):
            for inner_k, inner_v in v.items():
                out[f"{full_key}{sep}{inner_k}"] = inner_v
        else:
            out[full_key] = v
    return out


def guess_table(filename: str) -> Optional[str]:
    stem = normalize_col_name(Path(filename).stem)
    for table, meta in TABLE_REGISTRY.items():
        for hint in meta.get("file_hints", []):
            if normalize_col_name(hint) in stem:
                return table
    return None


# =============================================================================
# 11. ORCHESTRATION
# =============================================================================

class DumpRunner:
    def __init__(self, args: argparse.Namespace, conn):
        self.args = args
        self.conn = conn
        if conn is not None:
            self.schema = SchemaIntrospector(conn, args.db_name)
        else:
            self.schema = SchemaIntrospector.from_cache(Path(args.schema_cache))
        self.overrides_path = Path(args.overrides_file)
        self.overrides_all = load_overrides(self.overrides_path)

    def run_file(self, path: Path, table_hint: Optional[str]) -> dict:
        table = table_hint or guess_table(path.name)
        if not table:
            raise SystemExit(f"Could not infer target table for '{path.name}'. Pass --table explicitly.")
        if not self.schema.table_exists(table):
            raise SystemExit(
                f"Table '{table}' does not exist in the schema. If this is a new table "
                f"(e.g. BATCH), create it in MySQL first — the dumper adapts automatically "
                f"the moment it exists, no code changes needed here."
            )

        logging.info("=== Dumping %s -> %s (mode=%s) ===", path.name, table, self.args.mode)

        rows_raw = load_source_rows(path, sheet=getattr(self.args, "sheet", None))
        if not rows_raw:
            logging.warning("No data rows found in %s", path.name)
            return {"file": path.name, "table": table, "total": 0}

        source_columns = list(rows_raw[0].keys())
        registry_meta = TABLE_REGISTRY.get(table, {})
        table_overrides = self.overrides_all.setdefault(table, {})

        resolver = ColumnResolver(
            table=table,
            target_columns=list(self.schema.columns(table).keys()),
            synonyms=registry_meta.get("synonyms", {}),
            overrides=table_overrides,
            fuzzy_threshold=self.args.fuzzy_threshold,
            interactive=self.args.interactive,
        )
        col_map = resolver.resolve(source_columns)
        self._log_mapping_report(table, col_map)
        save_overrides(self.overrides_path, self.overrides_all)

        coercer = TypeCoercer(self.schema.columns(table))
        fk_resolver = ForeignKeyResolver(self.conn, self.schema, table)
        dup_guard = DuplicateGuard(self.conn, self.schema, table)
        processor = RowProcessor(
            table, self.schema, coercer, fk_resolver, dup_guard, self.args.defaults, self.args.on_duplicate,
        )

        processed: List[ProcessedRow] = []
        for i, raw_row in enumerate(rows_raw, start=2):  # row 1 is the header
            mapped = {
                col_map.source_to_target[s]: v
                for s, v in raw_row.items()
                if s in col_map.source_to_target
            }
            processed.append(processor.process(i, mapped))

        ok = [r for r in processed if r.status == "ok"]
        dup = [r for r in processed if r.status == "duplicate"]
        err = [r for r in processed if r.status == "error"]

        sql_path = None
        if self.args.mode == "sql-file":
            sql_path = Path(self.args.output_dir) / f"{table}_{path.stem}.sql"
        inserter = Inserter(self.conn, table, self.args.mode, self.args.batch_size, self.args.on_duplicate, sql_path)
        inserter.run(ok)

        self._write_quarantine(table, path, err, inserter.failed_rows)

        summary = {
            "file": path.name,
            "table": table,
            "total": len(processed),
            "inserted": inserter.inserted,
            "duplicates_skipped": len(dup),
            "validation_errors": len(err),
            "insert_failures": len(inserter.failed_rows),
        }
        logging.info("Result: %s", summary)
        return summary

    def _log_mapping_report(self, table: str, col_map: ColumnMapping) -> None:
        for target, method in sorted(col_map.method_log.items()):
            logging.debug("  %-28s <- matched via %s", target, method)
        if col_map.unmatched_source:
            logging.warning("Unmapped source columns in %s (ignored): %s", table, col_map.unmatched_source)
        cols = self.schema.columns(table)
        required_missing = [
            t for t in col_map.missing_target
            if not cols[t].is_nullable and cols[t].default is None and not cols[t].is_auto_increment
        ]
        if required_missing:
            logging.warning(
                "Target columns with NO source data and NO default in %s — every row will be "
                "quarantined unless you add a --defaults value: %s", table, required_missing,
            )

    def _write_quarantine(self, table: str, source_path: Path, err_rows: List[ProcessedRow],
                           insert_failures: List[Tuple[int, Dict[str, Any], str]]) -> None:
        out_dir = Path(self.args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if err_rows:
            qp = out_dir / f"{table}_{source_path.stem}_validation_errors.csv"
            with qp.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["source_row", "reason"])
                for r in err_rows:
                    w.writerow([r.row_number, r.reason])
            logging.info("Wrote %d validation-error rows to %s", len(err_rows), qp)
        if insert_failures:
            qp = out_dir / f"{table}_{source_path.stem}_insert_failures.csv"
            with qp.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["source_row", "values", "db_error"])
                for row_no, values, msg in insert_failures:
                    w.writerow([row_no, json.dumps(values, default=str), msg])
            logging.info("Wrote %d DB insert failures to %s", len(insert_failures), qp)


# =============================================================================
# 12. CLI
# =============================================================================

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fish Farm DB — scalable dump/import engine")
    p.add_argument("--input", required=True, help="A CSV/XLSX/JSON file, or a directory of them")
    p.add_argument("--sheet", default=None, help="Excel sheet name to read (default: first sheet)")
    p.add_argument("--table", help="Target table (overrides filename-based guess)")
    p.add_argument("--mode", choices=["execute", "dry-run", "sql-file"], default="dry-run")
    p.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    p.add_argument("--on-duplicate", choices=["skip", "upsert", "error"], default="skip")
    p.add_argument("--fuzzy-threshold", type=int, default=DEFAULT_FUZZY_THRESHOLD)
    p.add_argument("--interactive", action="store_true", help="Prompt for unmatched columns instead of dropping them")
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overrides-file", default=str(DEFAULT_OVERRIDES_FILE))
    p.add_argument("--schema-cache", help="JSON schema snapshot to use instead of a live DB "
                                           "(required for --mode sql-file with no DB access)")
    p.add_argument("--export-schema-cache", help="Connect, dump introspected schema for every "
                                                   "table to this JSON path, and exit")
    p.add_argument("--defaults", help='JSON of constant fallbacks, e.g. \'{"CREATED_BY": 1, '
                                       '"ENABLED": 1, "CREATED_ON": "NOW"}\'')
    p.add_argument("--db-host", default=DEFAULT_DB_CONFIG["host"])
    p.add_argument("--db-port", type=int, default=DEFAULT_DB_CONFIG["port"])
    p.add_argument("--db-user", default=DEFAULT_DB_CONFIG["user"])
    p.add_argument("--db-password", default=DEFAULT_DB_CONFIG["password"])
    p.add_argument("--db-name", default=DEFAULT_DB_CONFIG["database"])
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    user_defaults = json.loads(args.defaults) if args.defaults else {}
    # Merge: built-in defaults first, then user-supplied overrides win
    merged = dict(DEFAULT_COLUMN_VALUES)
    merged.update(user_defaults)
    args.defaults = merged
    return args


def connect_db(args: argparse.Namespace):
    if mysql is None:
        logging.warning("mysql-connector-python is not installed — offline mode only.")
        return None
    try:
        return mysql.connector.connect(
            host=args.db_host, port=args.db_port, user=args.db_user,
            password=args.db_password, database=args.db_name,
        )
    except MySQLError as exc:
        logging.warning(
            "Could not connect to MySQL (%s) — falling back to offline mode if a "
            "--schema-cache was provided.", exc,
        )
        return None


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)

    conn = connect_db(args)

    if args.export_schema_cache:
        if conn is None:
            raise SystemExit("Need a live DB connection to export a schema cache.")
        schema = SchemaIntrospector(conn, args.db_name)
        cur = conn.cursor()
        cur.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=%s", (args.db_name,))
        tables = [t for (t,) in cur.fetchall()]
        cur.close()
        for t in tables:
            schema.columns(t)
            schema.primary_key(t)
            schema.unique_keys(t)
            schema.foreign_keys(t)
        schema.export_cache(Path(args.export_schema_cache))
        logging.info("Schema cache written to %s (%d tables)", args.export_schema_cache, len(tables))
        conn.close()
        return

    if conn is None and not args.schema_cache:
        raise SystemExit(
            "No live DB connection and no --schema-cache provided. Either fix the DB "
            "credentials, or run --export-schema-cache once from a machine that can reach "
            "the database, then reuse that file with --schema-cache."
        )
    if conn is None and args.mode != "sql-file":
        raise SystemExit(
            "Offline mode (schema cache, no live DB) only supports --mode sql-file — "
            "duplicate and foreign-key VALUE checks need a real connection."
        )

    runner = DumpRunner(args, conn)

    in_path = Path(args.input)
    if in_path.is_dir():
        files = (sorted(in_path.glob("*.csv")) + sorted(in_path.glob("*.xlsx"))
                 + sorted(in_path.glob("*.xls")) + sorted(in_path.glob("*.json")))
    else:
        files = [in_path]

    summaries = []
    for f in files:
        try:
            summaries.append(runner.run_file(f, args.table))
        except SystemExit:
            raise
        except Exception as exc:  # keep going — one bad file shouldn't kill the whole batch
            logging.error("Failed on %s: %s", f.name, exc)

    logging.info("=== DONE ===\n%s", json.dumps(summaries, indent=2))

    if conn:
        conn.close()


if __name__ == "__main__":
    main()
