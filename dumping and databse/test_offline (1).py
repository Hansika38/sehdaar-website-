"""
Offline unit tests for fish_farm_dumper.py — no live MySQL server needed.
Exercises the parts most likely to break in the real world: column fuzzy
matching, type coercion, FK resolution (natural-key + numeric), duplicate
detection, and end-to-end row processing with a hand-built fake schema.

Run:  python3 test_offline.py -v
"""

import unittest
from unittest.mock import MagicMock
from pathlib import Path

from fish_farm_dumper_v3 import (
    normalize_col_name, ColumnDef, ColumnResolver, TypeCoercer, CoercionError,
    ForeignKeyResolver, DuplicateGuard, RowProcessor, Inserter, ProcessedRow,
)


class TestNormalize(unittest.TestCase):
    def test_normalize_collapses_noise(self):
        self.assertEqual(normalize_col_name("Farm Nam"), "farmnam")
        self.assertEqual(normalize_col_name("farm_nm"), "farmnm")
        self.assertEqual(normalize_col_name("  FARM   NAME  "), "farmname")
        self.assertEqual(normalize_col_name(None), "")


class TestColumnResolver(unittest.TestCase):
    def setUp(self):
        self.targets = ["FARM_NAME", "TOTAL_AREA_ACRE", "ADDRESS", "LICENCE_NUMBER"]

    def test_exact_match_after_normalization(self):
        r = ColumnResolver("FARM_T", self.targets, {}, {})
        m = r.resolve(["Farm Name", "Address"])
        self.assertEqual(m.source_to_target["Farm Name"], "FARM_NAME")
        self.assertEqual(m.source_to_target["Address"], "ADDRESS")
        self.assertEqual(m.method_log["FARM_NAME"], "exact")

    def test_synonym_match(self):
        synonyms = {"FARM_NAME": ["farm nam", "name of farm"]}
        r = ColumnResolver("FARM_T", self.targets, synonyms, {})
        m = r.resolve(["Farm Nam"])
        self.assertEqual(m.source_to_target["Farm Nam"], "FARM_NAME")
        self.assertEqual(m.method_log["FARM_NAME"], "synonym")

    def test_fuzzy_match_catches_typo(self):
        r = ColumnResolver("FARM_T", self.targets, {}, {}, fuzzy_threshold=80)
        m = r.resolve(["Farm Nmae"])  # transposed letters, no synonym seeded
        self.assertEqual(m.source_to_target["Farm Nmae"], "FARM_NAME")
        self.assertTrue(m.method_log["FARM_NAME"].startswith("fuzzy"))

    def test_unmatchable_column_is_reported_not_dropped_silently(self):
        r = ColumnResolver("FARM_T", self.targets, {}, {}, fuzzy_threshold=90)
        m = r.resolve(["Completely Unrelated Header Xyz"])
        self.assertIn("Completely Unrelated Header Xyz", m.unmatched_source)

    def test_extra_column_and_missing_column_both_handled(self):
        r = ColumnResolver("FARM_T", self.targets, {}, {}, fuzzy_threshold=90)
        m = r.resolve(["Farm Name", "Some Extra Column Nobody Asked For"])
        self.assertIn("Some Extra Column Nobody Asked For", m.unmatched_source)
        self.assertIn("TOTAL_AREA_ACRE", m.missing_target)
        self.assertIn("ADDRESS", m.missing_target)

    def test_high_confidence_fuzzy_is_learned_into_overrides(self):
        overrides = {}
        r = ColumnResolver("FARM_T", self.targets, {}, overrides, fuzzy_threshold=80)
        r.resolve(["FARM_NAMES"])  # one-character typo -> high but non-exact score
        self.assertIn(normalize_col_name("FARM_NAMES"), overrides)

    def test_two_source_columns_cannot_claim_the_same_target(self):
        r = ColumnResolver("FARM_T", self.targets, {}, {}, fuzzy_threshold=70)
        m = r.resolve(["Farm Name", "Farm Nmae"])
        # first one should take the exact/best slot; second must not silently
        # overwrite it — it should either go elsewhere or end up unmatched
        mapped_targets = list(m.source_to_target.values())
        self.assertEqual(len(mapped_targets), len(set(mapped_targets)))


class TestTypeCoercer(unittest.TestCase):
    def setUp(self):
        self.cols = {
            "AREA_ACRE": ColumnDef("AREA_ACRE", "decimal", True, None, False, None),
            "POND_ID": ColumnDef("POND_ID", "int", False, None, False, None),
            "ENABLED": ColumnDef("ENABLED", "tinyint", False, "1", False, None),
            "CREATED_ON": ColumnDef("CREATED_ON", "datetime", True, None, False, None),
            "LICENCE_EXPIRY": ColumnDef("LICENCE_EXPIRY", "date", True, None, False, None),
            "GENDER": ColumnDef("GENDER", "enum", False, None, False, None,
                                 enum_values=["MALE", "FEMALE", "UNKNOWN"]),
            "WATER_SOURCE": ColumnDef("WATER_SOURCE", "set", True, None, False, None,
                                       enum_values=["RIVER", "BOREHOLE", "SEA", "RAINWATER"]),
            "FARM_NAME": ColumnDef("FARM_NAME", "varchar", False, None, False, 10),
        }
        self.c = TypeCoercer(self.cols)

    def test_int_from_spreadsheet_float_string(self):
        self.assertEqual(self.c.coerce("POND_ID", "12.0"), 12)

    def test_decimal(self):
        self.assertAlmostEqual(self.c.coerce("AREA_ACRE", "3.75"), 3.75)

    def test_tinyint_boolean_words(self):
        self.assertEqual(self.c.coerce("ENABLED", "yes"), 1)
        self.assertEqual(self.c.coerce("ENABLED", "No"), 0)
        self.assertEqual(self.c.coerce("ENABLED", "1"), 1)

    def test_date_multiple_formats(self):
        self.assertEqual(self.c.coerce("LICENCE_EXPIRY", "2025-01-15"), "2025-01-15")
        self.assertEqual(self.c.coerce("LICENCE_EXPIRY", "15/01/2025"), "2025-01-15")

    def test_datetime(self):
        self.assertEqual(self.c.coerce("CREATED_ON", "2025-01-15 10:30:00"), "2025-01-15 10:30:00")

    def test_enum_case_insensitive_and_typo_tolerant(self):
        self.assertEqual(self.c.coerce("GENDER", "male"), "MALE")
        self.assertEqual(self.c.coerce("GENDER", "FEMAL"), "FEMALE")  # fuzzy

    def test_enum_rejects_garbage(self):
        with self.assertRaises(CoercionError):
            self.c.coerce("GENDER", "SPACESHIP")

    def test_set_multi_value(self):
        self.assertEqual(self.c.coerce("WATER_SOURCE", "river, Rainwater"), "RIVER,RAINWATER")

    def test_varchar_truncation(self):
        self.assertEqual(self.c.coerce("FARM_NAME", "This Is Way Too Long"), "This Is Wa")

    def test_blank_and_none_become_none(self):
        self.assertIsNone(self.c.coerce("AREA_ACRE", ""))
        self.assertIsNone(self.c.coerce("AREA_ACRE", None))

    def test_bad_int_raises(self):
        with self.assertRaises(CoercionError):
            self.c.coerce("POND_ID", "not-a-number")


class FakeSchema:
    """Minimal stand-in for SchemaIntrospector, built by hand for tests."""
    def __init__(self, columns, pk, uniques, fks):
        self._columns = columns
        self._pk = pk
        self._uniques = uniques
        self._fks = fks

    def columns(self, table):
        return self._columns

    def primary_key(self, table):
        return self._pk

    def unique_keys(self, table):
        return self._uniques

    def foreign_keys(self, table):
        return self._fks


def make_cursor_mock(fetchall_return):
    cur = MagicMock()
    cur.fetchall.return_value = fetchall_return
    return cur


class TestForeignKeyResolver(unittest.TestCase):
    def test_numeric_id_validated_against_real_values(self):
        conn = MagicMock()
        # FARM_T is in NATURAL_KEY_LOOKUP -> _load() queries ids, then names
        cur_ids = make_cursor_mock([(1,), (2,), (3,)])
        cur_names = make_cursor_mock([("Farm One", 1), ("Farm Two", 2), ("Farm Three", 3)])
        conn.cursor.side_effect = [cur_ids, cur_names]
        schema = FakeSchema({}, [], [], [("FARM_ID", "FARM_T", "FARM_ID")])
        fk = ForeignKeyResolver(conn, schema, "POND_T")
        resolved, err = fk.resolve("FARM_ID", "FARM_T", "FARM_ID", "2")
        self.assertEqual(resolved, 2)
        self.assertIsNone(err)

    def test_numeric_id_not_found_is_rejected(self):
        conn = MagicMock()
        cur_ids = make_cursor_mock([(1,), (2,), (3,)])
        cur_names = make_cursor_mock([("Farm One", 1), ("Farm Two", 2), ("Farm Three", 3)])
        conn.cursor.side_effect = [cur_ids, cur_names]
        schema = FakeSchema({}, [], [], [("FARM_ID", "FARM_T", "FARM_ID")])
        fk = ForeignKeyResolver(conn, schema, "POND_T")
        resolved, err = fk.resolve("FARM_ID", "FARM_T", "FARM_ID", "999")
        self.assertIsNone(resolved)
        self.assertIn("does not exist", err)

    def test_natural_key_name_resolved_to_id(self):
        conn = MagicMock()
        cur_ids = make_cursor_mock([(1,), (2,)])
        cur_names = make_cursor_mock([("North Pond", 1), ("South Pond", 2)])
        conn.cursor.side_effect = [cur_ids, cur_names]
        schema = FakeSchema({}, [], [], [("POND_ID", "POND_T", "POND_ID")])
        fk = ForeignKeyResolver(conn, schema, "FISH_T")
        resolved, err = fk.resolve("POND_ID", "POND_T", "POND_ID", "north pond")
        self.assertEqual(resolved, 1)
        self.assertIsNone(err)

    def test_offline_mode_accepts_numeric_without_db_check(self):
        schema = FakeSchema({}, [], [], [("FARM_ID", "FARM_T", "FARM_ID")])
        fk = ForeignKeyResolver(None, schema, "POND_T")
        resolved, err = fk.resolve("FARM_ID", "FARM_T", "FARM_ID", "42")
        self.assertEqual(resolved, 42)
        self.assertIsNone(err)


class TestDuplicateGuard(unittest.TestCase):
    def test_catches_duplicate_against_existing_db_rows(self):
        conn = MagicMock()
        cur = make_cursor_mock([("a@example.com",)])
        conn.cursor.return_value = cur
        schema = FakeSchema({}, [], [["LOGIN_EMAIL"]], [])
        guard = DuplicateGuard(conn, schema, "LOGIN_T")
        self.assertEqual(guard.is_duplicate({"LOGIN_EMAIL": "a@example.com"}), ["LOGIN_EMAIL"])
        self.assertIsNone(guard.is_duplicate({"LOGIN_EMAIL": "b@example.com"}))

    def test_catches_duplicate_within_same_file(self):
        conn = MagicMock()
        cur = make_cursor_mock([])
        conn.cursor.return_value = cur
        schema = FakeSchema({}, [], [["LOGIN_EMAIL"]], [])
        guard = DuplicateGuard(conn, schema, "LOGIN_T")
        row = {"LOGIN_EMAIL": "a@example.com"}
        self.assertIsNone(guard.is_duplicate(row))
        guard.remember(row)
        self.assertEqual(guard.is_duplicate(row), ["LOGIN_EMAIL"])

    def test_nulls_are_never_flagged_as_duplicate(self):
        schema = FakeSchema({}, [], [["OPTIONAL_CODE"]], [])
        guard = DuplicateGuard(None, schema, "SOME_T")
        row = {"OPTIONAL_CODE": None}
        guard.remember(row)
        self.assertIsNone(guard.is_duplicate(row))


class TestRowProcessorEndToEnd(unittest.TestCase):
    def setUp(self):
        self.columns = {
            "POND_ID": ColumnDef("POND_ID", "int", False, None, True, None),
            "FARM_ID": ColumnDef("FARM_ID", "int", False, None, False, None),
            "POND_NAME": ColumnDef("POND_NAME", "varchar", False, None, False, 100),
            "AREA_ACRE": ColumnDef("AREA_ACRE", "decimal", True, None, False, None),
            "ENABLED": ColumnDef("ENABLED", "tinyint", False, "1", False, None),
            "CREATED_ON": ColumnDef("CREATED_ON", "datetime", True, None, False, None),
        }
        self.schema = FakeSchema(
            self.columns, ["POND_ID"], [], [("FARM_ID", "FARM_T", "FARM_ID")],
        )
        self.coercer = TypeCoercer(self.columns)

    def _fk_resolver(self, valid_farm_ids=(1, 2, 3)):
        conn = MagicMock()
        cur_ids = make_cursor_mock([(i,) for i in valid_farm_ids])
        # FARM_T is in NATURAL_KEY_LOOKUP, so _load() also queries name->id
        cur_names = make_cursor_mock([("Farm One", 1), ("Farm Two", 2), ("Farm Three", 3)])
        conn.cursor.side_effect = [cur_ids, cur_names]
        return ForeignKeyResolver(conn, self.schema, "POND_T")

    def test_valid_row_is_accepted(self):
        dup = DuplicateGuard(None, self.schema, "POND_T")
        proc = RowProcessor("POND_T", self.schema, self.coercer, self._fk_resolver(), dup, {}, "skip")
        result = proc.process(2, {"FARM_ID": "1", "POND_NAME": "Pond A", "AREA_ACRE": "2.5"})
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.values["FARM_ID"], 1)
        self.assertEqual(result.values["POND_NAME"], "Pond A")

    def test_bad_fk_quarantines_row_with_clear_reason(self):
        dup = DuplicateGuard(None, self.schema, "POND_T")
        proc = RowProcessor("POND_T", self.schema, self.coercer, self._fk_resolver(), dup, {}, "skip")
        result = proc.process(3, {"FARM_ID": "999", "POND_NAME": "Pond B"})
        self.assertEqual(result.status, "error")
        self.assertIn("does not exist", result.reason)

    def test_missing_required_column_quarantines_row(self):
        dup = DuplicateGuard(None, self.schema, "POND_T")
        proc = RowProcessor("POND_T", self.schema, self.coercer, self._fk_resolver(), dup, {}, "skip")
        result = proc.process(4, {"FARM_ID": "1"})  # POND_NAME missing, NOT NULL, no default
        self.assertEqual(result.status, "error")
        self.assertIn("POND_NAME", result.reason)

    def test_defaults_fill_gaps(self):
        dup = DuplicateGuard(None, self.schema, "POND_T")
        proc = RowProcessor(
            "POND_T", self.schema, self.coercer, self._fk_resolver(), dup,
            defaults={"CREATED_ON": "NOW"}, on_duplicate="skip",
        )
        result = proc.process(5, {"FARM_ID": "1", "POND_NAME": "Pond C"})
        self.assertEqual(result.status, "ok")
        self.assertIsNotNone(result.values["CREATED_ON"])


class TestInserterModes(unittest.TestCase):
    def test_dry_run_counts_without_touching_db(self):
        rows = [ProcessedRow(2, {"POND_NAME": "A", "FARM_ID": 1}, "ok")]
        ins = Inserter(None, "POND_T", "dry-run", 500, "skip")
        ins.run(rows)
        self.assertEqual(ins.inserted, 1)

    def test_sql_file_mode_writes_valid_looking_sql(self, tmp_path=Path("C:/temp/dumper_test_out")):
        tmp_path.mkdir(parents=True, exist_ok=True)
        out = tmp_path / "test.sql"
        rows = [ProcessedRow(2, {"POND_NAME": "O'Brien's Pond", "FARM_ID": 1}, "ok")]
        ins = Inserter(None, "POND_T", "sql-file", 500, "skip", sql_out_path=out)
        ins.run(rows)
        content = out.read_text()
        self.assertIn("INSERT INTO `POND_T`", content)
        self.assertIn("O\\'Brien", content)  # quote escaped, not left dangling

    def test_upsert_mode_adds_on_duplicate_clause(self):
        rows = [ProcessedRow(2, {"POND_NAME": "A", "FARM_ID": 1}, "ok")]
        out = Path("C:/temp/dumper_test_out/upsert.sql")
        out.parent.mkdir(parents=True, exist_ok=True)
        ins = Inserter(None, "POND_T", "sql-file", 500, "upsert", sql_out_path=out)
        ins.run(rows)
        self.assertIn("ON DUPLICATE KEY UPDATE", out.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
