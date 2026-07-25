-- =============================================================================
-- FISH FARM DB — ROLLBACK ALL TEST SEED DATA
-- =============================================================================
-- Deletes everything inserted by seed_test_data.sql + dumper test runs
-- in REVERSE FK dependency order so no constraint violations occur.
--
-- Run:  mysql -u root -p FISH_FARM_DB < rollback_seed_data.sql
-- =============================================================================

SET FOREIGN_KEY_CHECKS = 0;

-- Child tables first (dumper-inserted data)
DELETE FROM sensor_realtime_t;
DELETE FROM sensor_incident_t;
DELETE FROM sensor_alert_t;
DELETE FROM sensor_ref_t;
DELETE FROM device_setting_t;
DELETE FROM device_t;
DELETE FROM fish_t;
DELETE FROM medical_record_t;
DELETE FROM batch_t;
DELETE FROM fish_report_t;
DELETE FROM housekeeping_t;
DELETE FROM pond_water_source_t;
DELETE FROM pond_lease_t;
DELETE FROM pond_public_permit_t;
DELETE FROM pond_t;
DELETE FROM feedback_t;
DELETE FROM visitor_log_t;
DELETE FROM staff_t;
DELETE FROM login_log_t;

-- Parent tables (seed data)
DELETE FROM farm_t;
DELETE FROM user_t;
DELETE FROM login_t WHERE LOGIN_EMAIL LIKE '%fishfarm.test';
DELETE FROM water_source_t;

-- System/audit tables
DELETE FROM audit_log_t;
DELETE FROM system_log_t;

SET FOREIGN_KEY_CHECKS = 1;

-- Verify everything is clean
SELECT 'login_t' AS tbl, COUNT(*) AS remaining FROM login_t WHERE LOGIN_EMAIL LIKE '%fishfarm.test'
UNION ALL SELECT 'user_t', COUNT(*) FROM user_t
UNION ALL SELECT 'farm_t', COUNT(*) FROM farm_t
UNION ALL SELECT 'pond_t', COUNT(*) FROM pond_t
UNION ALL SELECT 'fish_t', COUNT(*) FROM fish_t
UNION ALL SELECT 'device_t', COUNT(*) FROM device_t
UNION ALL SELECT 'sensor_ref_t', COUNT(*) FROM sensor_ref_t
UNION ALL SELECT 'sensor_realtime_t', COUNT(*) FROM sensor_realtime_t;
