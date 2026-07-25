-- =============================================================================
-- ROLLBACK SCRIPT — Undo schema changes applied on 2026-07-23
-- =============================================================================

-- -------------------------------------------------------
-- 1. Drop UNIQUE KEY added to POND_T
-- -------------------------------------------------------
ALTER TABLE `POND_T`
  DROP INDEX `UQ_POND_FARM_NAME`;

-- -------------------------------------------------------
-- 2. Drop UNIQUE KEY added to STAFF_T
-- -------------------------------------------------------
ALTER TABLE `STAFF_T`
  DROP INDEX `UQ_STAFF_FARM_MOBILE`;

-- -------------------------------------------------------
-- NOTE: To fully rollback stored procedure changes
--       (sp_introduce_fish and sp_generate_weekly_report),
--       restore from the backup file at:
--
--       C:\Users\LENOVO\Downloads\final.schema.dikhana 2.BACKUP.sql
--
--       The following SPs were modified:
--         - sp_introduce_fish: removed p_size_at_intro_cm and
--           p_weight_at_intro_g parameters; removed WEIGHT_G from audit JSON.
--         - sp_generate_weekly_report: removed v_avg_weight and
--           v_medical_events calculations; removed AVG_WEIGHT_G and
--           MEDICAL_EVENTS from INSERT into FISH_REPORT_T.
-- -------------------------------------------------------
