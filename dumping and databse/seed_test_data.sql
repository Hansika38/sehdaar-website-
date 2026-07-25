-- =============================================================================
-- FISH FARM DB — TEST SEED DATA
-- =============================================================================
-- Purpose: Populate the minimum parent tables so the dumper sample files
--          (fish records, pond CSV, sensor readings) can be tested.
-- 
-- All rows are tagged with CREATED_BY = NULL and a recognisable pattern
-- so they are easy to identify and roll back.
--
-- Run:   mysql -u root -p FISH_FARM_DB < seed_test_data.sql
-- Undo:  mysql -u root -p FISH_FARM_DB < rollback_seed_data.sql
-- =============================================================================

SET @now = NOW();

-- -----------------------------------------------------------------------------
-- 1. LOGIN_T — two test logins (admin + supplier)
-- -----------------------------------------------------------------------------
INSERT INTO login_t (LOGIN_EMAIL, LOGIN_PASSWORD, ROLE_ID, SALT, CREATED_ON)
VALUES
  ('testadmin@fishfarm.test', 'TEST_HASHED_PW_001', 1, 'TEST_SALT_001', @now),
  ('testsupplier@fishfarm.test', 'TEST_HASHED_PW_002', 3, 'TEST_SALT_002', @now);

-- Capture the auto-generated IDs
SET @login1 = (SELECT LOGIN_ID FROM login_t WHERE LOGIN_EMAIL = 'testadmin@fishfarm.test');
SET @login2 = (SELECT LOGIN_ID FROM login_t WHERE LOGIN_EMAIL = 'testsupplier@fishfarm.test');

-- -----------------------------------------------------------------------------
-- 2. USER_T — admin (USER_ID will be 1) + supplier (USER_ID will be 2)
--    SUPPLIER_ID=2 in sample_fish_records references user_t.USER_ID
-- -----------------------------------------------------------------------------
INSERT INTO user_t (LOGIN_ID, DISPLAY_NAME, ENTITY_TYPE, MOBILE, CREATED_ON)
VALUES
  (@login1, 'Test Admin User', 'INDIVIDUAL', '9876543210', @now),
  (@login2, 'Test Supplier Co.', 'COMPANY', '9876543211', @now);

SET @user1 = (SELECT USER_ID FROM user_t WHERE LOGIN_ID = @login1);
SET @user2 = (SELECT USER_ID FROM user_t WHERE LOGIN_ID = @login2);

-- -----------------------------------------------------------------------------
-- 3. FARM_T — two farms (FARM_ID 1 and 2, referenced by pond CSV)
-- -----------------------------------------------------------------------------
INSERT INTO farm_t (USER_ID, FARM_NAME, ADDRESS, TOTAL_AREA_ACRE, CREATED_ON)
VALUES
  (@user1, 'North Kerala Test Farm', 'Thrissur, Kerala', 12.5, @now),
  (@user1, 'South Kerala Test Farm', 'Kollam, Kerala', 8.0, @now);

SET @farm1 = (SELECT FARM_ID FROM farm_t WHERE FARM_NAME = 'North Kerala Test Farm');
SET @farm2 = (SELECT FARM_ID FROM farm_t WHERE FARM_NAME = 'South Kerala Test Farm');

-- -----------------------------------------------------------------------------
-- 4. WATER_SOURCE_T — needed for pond_water_source_t (pond CSV has WATER_SOURCE)
-- -----------------------------------------------------------------------------
INSERT INTO water_source_t (SOURCE_NAME, DESCRIPTION, CREATED_ON)
VALUES
  ('RIVER', 'River water source', @now),
  ('BOREHOLE', 'Borehole/well water', @now),
  ('MUNICIPAL', 'Municipal water supply', @now),
  ('SEA', 'Sea water', @now),
  ('RAINWATER', 'Rainwater harvesting', @now);

-- -----------------------------------------------------------------------------
-- 5. DEVICE_T — one IoT gateway per pond (needed for sensor_ref_t)
--    We insert these AFTER ponds are created by the dumper, so we use
--    a separate step. See below after pond creation.
-- -----------------------------------------------------------------------------
-- (Will be inserted after ponds exist)

-- =============================================================================
-- VERIFICATION — confirm seed data is in place
-- =============================================================================
SELECT 'LOGIN_T' AS tbl, COUNT(*) AS cnt FROM login_t WHERE LOGIN_EMAIL LIKE '%fishfarm.test'
UNION ALL
SELECT 'USER_T', COUNT(*) FROM user_t WHERE DISPLAY_NAME LIKE 'Test%'
UNION ALL
SELECT 'FARM_T', COUNT(*) FROM farm_t WHERE FARM_NAME LIKE '%Test Farm'
UNION ALL
SELECT 'WATER_SOURCE_T', COUNT(*) FROM water_source_t;
