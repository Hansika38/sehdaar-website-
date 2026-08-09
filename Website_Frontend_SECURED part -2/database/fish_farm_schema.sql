-- =============================================================================
-- FISH FARM MANAGEMENT SYSTEM — DATABASE SCHEMA
-- Version      : 2.0.0
-- Engine       : MySQL 8.0+ (InnoDB)
-- Character Set: utf8mb4 (full Unicode + emoji support)
-- Architecture : Client-Server (Multi-tenant, role-based)
-- This is Developed by Hansika & Nayan
-- file to be checked by sehdaar 
-- =============================================================================

-- =============================================================================

-- =============================================================================
-- DATABASE CREATION — Safe for repeated runs
-- =============================================================================
CREATE DATABASE IF NOT EXISTS `FISH_FARM_DB`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_general_ci;

USE `FISH_FARM_DB`;

SET SQL_MODE   = "NO_AUTO_VALUE_ON_ZERO";
SET time_zone  = "+00:00";
SET NAMES utf8mb4;


-- =============================================================================
-- DROP SCHEDULED EVENT (must be dropped before stored procedures)
-- =============================================================================
DROP EVENT IF EXISTS `ev_run_archival_job`;

-- =============================================================================
-- DROP STORED PROCEDURES (must be dropped before tables)
-- =============================================================================
DROP PROCEDURE IF EXISTS `sp_introduce_fish`;
DROP PROCEDURE IF EXISTS `sp_record_culling`;
DROP PROCEDURE IF EXISTS `sp_transfer_fish`;
DROP PROCEDURE IF EXISTS `sp_record_medical_event`;
DROP PROCEDURE IF EXISTS `sp_archive_sensor_data`;
DROP PROCEDURE IF EXISTS `sp_generate_weekly_report`;
DROP PROCEDURE IF EXISTS `sp_assign_task`;
DROP PROCEDURE IF EXISTS `sp_complete_task`;
DROP PROCEDURE IF EXISTS `sp_upsert_app_setting`;
DROP PROCEDURE IF EXISTS `sp_upsert_device_setting`;
DROP PROCEDURE IF EXISTS `sp_add_pond_lease`;
DROP PROCEDURE IF EXISTS `sp_add_pond_permit`;
DROP PROCEDURE IF EXISTS `sp_record_batch`;

-- =============================================================================
-- DROP ORDER (reverse FK dependency — child tables dropped before parents)
-- Moved to BEFORE CREATE TABLE statements so the database can be
-- run 500 times back-to-back without any error.
-- =============================================================================
DROP TABLE IF EXISTS `BATCH_T`;
DROP TABLE IF EXISTS `DEVICE_SETTING_T`;
DROP TABLE IF EXISTS `APP_SETTING_T`;
DROP TABLE IF EXISTS `SYSTEM_LOG_T`;
DROP TABLE IF EXISTS `LOGIN_LOG_T`;
DROP TABLE IF EXISTS `AUDIT_LOG_T`;
DROP TABLE IF EXISTS `FEEDBACK_T`;
DROP TABLE IF EXISTS `VISITOR_LOG_T`;
DROP TABLE IF EXISTS `MEDICAL_RECORD_T`;
DROP TABLE IF EXISTS `FISH_REPORT_T`;
DROP TABLE IF EXISTS `FISH_T`;
DROP TABLE IF EXISTS `FISH_SPECIES_T`;
DROP TABLE IF EXISTS `HOUSEKEEPING_T`;
DROP TABLE IF EXISTS `JOB_T`;
DROP TABLE IF EXISTS `STAFF_T`;
DROP TABLE IF EXISTS `SENSOR_INCIDENT_T`;
DROP TABLE IF EXISTS `SENSOR_ALERT_T`;
DROP TABLE IF EXISTS `SENSOR_ARCHIVE_T`;
DROP TABLE IF EXISTS `SENSOR_REALTIME_T`;
DROP TABLE IF EXISTS `SENSOR_REF_T`;
DROP TABLE IF EXISTS `SENSOR_AREA_T`;
DROP TABLE IF EXISTS `SENSOR_TYPE_T`;
DROP TABLE IF EXISTS `DEVICE_T`;
DROP TABLE IF EXISTS `POND_PUBLIC_PERMIT_T`;
DROP TABLE IF EXISTS `POND_LEASE_T`;
DROP TABLE IF EXISTS `POND_T`;
DROP TABLE IF EXISTS `FARM_T`;
DROP TABLE IF EXISTS `USER_T`;
DROP TABLE IF EXISTS `LOGIN_T`;
DROP TABLE IF EXISTS `LOGIN_ROLE_T`;

-- =============================================================================
-- DOMAIN 1 — IDENTITY & ACCESS MANAGEMENT
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 01 — LOGIN_ROLE_T
-- PURPOSE : Role catalogue. Every user in the system must have exactly one role.
--           Adding a new role = one INSERT. No code change ever needed.
-- -----------------------------------------------------------------------------
CREATE TABLE `LOGIN_ROLE_T` (
    `ROLE_ID`       INT          NOT NULL AUTO_INCREMENT,
    `ROLE_NAME`     VARCHAR(45)  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL
                    COMMENT 'e.g. SUPER_ADMIN / FARMER / SUPPLIER / SUPERVISOR / STAFF / VIEWER',
    `DESCRIPTION`   VARCHAR(255) DEFAULT NULL
                    COMMENT 'Human-readable description of what this role can do',
    `ENABLED`       TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`    DATETIME     DEFAULT NULL,
    `CREATED_BY`    INT          DEFAULT NULL,
    `UPDATED_ON`    DATETIME     DEFAULT NULL,
    `UPDATED_BY`    INT          DEFAULT NULL,
    PRIMARY KEY (`ROLE_ID`),
    UNIQUE KEY `UQ_ROLE_NAME` (`ROLE_NAME`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Role catalogue for role-based access control (RBAC)';

-- -----------------------------------------------------------------------------
-- TABLE 02 — LOGIN_T
-- PURPOSE : Stores credentials for every user.
--           TWO_FA_SECRET removed — replaced by OTP columns.
--           OTP flow: OTP_CODE generated server-side, stored hashed,
--           expires after OTP_EXPIRES datetime, cleared after successful login.
--           RESET_TOKEN retained for forgot-password flow (different from OTP).
-- -----------------------------------------------------------------------------
CREATE TABLE `LOGIN_T` (
    `LOGIN_ID`           INT          NOT NULL AUTO_INCREMENT,
    `LOGIN_EMAIL`        VARCHAR(100) NOT NULL
                         COMMENT 'Primary login identifier — must be unique',
    `LOGIN_PASSWORD`     VARCHAR(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL
                         COMMENT 'PBKDF2 salted hash — never plain text',
    `ROLE_ID`            INT          NOT NULL DEFAULT 5
                         COMMENT 'FK to LOGIN_ROLE_T',
    `IS_LOGGED_IN`       TINYINT      NOT NULL DEFAULT 0
                         COMMENT '1 = active session exists',
    `LAST_LOGIN`         DATETIME     DEFAULT NULL
                         COMMENT 'Timestamp of last successful login',
    `LOGIN_ATTEMPTS`     INT          NOT NULL DEFAULT 0
                         COMMENT 'Failed attempt counter — used for lockout logic',
    `ITERATIONS`         INT          NOT NULL DEFAULT 10000
                         COMMENT 'PBKDF2 iteration count for password hashing strength',
    `SALT`               VARCHAR(32)  NOT NULL DEFAULT 'CHANGEME'
                         COMMENT 'Random string mixed into password hash',
    -- OTP columns (replaces TWO_FA_SECRET)
    `OTP_CODE`           VARCHAR(128) DEFAULT NULL
                         COMMENT 'Hashed OTP sent to user mobile/email for login verification',
    `OTP_EXPIRES`        DATETIME     DEFAULT NULL
                         COMMENT 'OTP expiry — typically NOW() + 5 minutes',
    `OTP_VERIFIED`       TINYINT      NOT NULL DEFAULT 0
                         COMMENT '1 = OTP successfully verified for current session',
    `OTP_ATTEMPTS`       INT          NOT NULL DEFAULT 0
                         COMMENT 'Number of wrong OTP attempts — lockout after threshold',
    -- Password reset (separate from OTP)
    `RESET_TOKEN`        VARCHAR(128) DEFAULT NULL
                         COMMENT 'Forgot-password token — different from OTP',
    `RESET_EXPIRES`      DATETIME     DEFAULT NULL
                         COMMENT 'Reset token expiry datetime',
    -- Notification preferences
    `MOBILE_IS_ENABLED`  TINYINT      NOT NULL DEFAULT 1
                         COMMENT '1 = SMS/WhatsApp OTP and alerts enabled',
    `EMAIL_IS_ENABLED`   TINYINT      NOT NULL DEFAULT 1
                         COMMENT '1 = Email OTP and alerts enabled',
    `ENABLED`            TINYINT      NOT NULL DEFAULT 1
                         COMMENT '0 = account suspended — cannot log in',
    `CREATED_ON`         DATETIME     DEFAULT NULL,
    `CREATED_BY`         INT          DEFAULT NULL,
    `UPDATED_ON`         DATETIME     DEFAULT NULL,
    `UPDATED_BY`         INT          DEFAULT NULL,
    PRIMARY KEY (`LOGIN_ID`),
    UNIQUE KEY `UQ_LOGIN_EMAIL` (`LOGIN_EMAIL`),
    KEY `FK_LOGIN_ROLE_idx` (`ROLE_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='User credentials and OTP authentication store';

-- -----------------------------------------------------------------------------
-- TABLE 03 — USER_T
-- PURPOSE : Profile table for every user — farmer or supplier.
--           USER_TYPE removed (handled by LOGIN_ROLE_T ROLE_NAME).
--           NATIONAL_ID replaced by AADHAAR_ID.
--           BANK_BRANCH_NUMBER and BANK_ACCOUNT_NAME added.
--           ENTITY_TYPE distinguishes individual / company / joint group.
-- -----------------------------------------------------------------------------
CREATE TABLE `USER_T` (
    `USER_ID`             INT           NOT NULL AUTO_INCREMENT,
    `LOGIN_ID`            INT           NOT NULL
                          COMMENT 'FK to LOGIN_T — one login per user profile',
    -- Identity
    `DISPLAY_NAME`        VARCHAR(100)  NOT NULL
                          COMMENT 'Name shown on dashboards — person name, company name, or group name',
    `LEGAL_NAME`          VARCHAR(100)  DEFAULT NULL
                          COMMENT 'Official registered name for documents and contracts',
    `ENTITY_TYPE`         ENUM('INDIVIDUAL','COMPANY','JOINT_GROUP') NOT NULL DEFAULT 'INDIVIDUAL'
                          COMMENT 'Legal structure of this user entity',
    -- Government ID
    `AADHAAR_ID`          VARCHAR(20)   DEFAULT NULL
                          COMMENT 'Aadhaar card number (12-digit) for KYC compliance',
    -- Contact
    `ADDRESS`             VARCHAR(255)  DEFAULT NULL,
    `MOBILE`              VARCHAR(20)   DEFAULT NULL,
    `EMAIL`               VARCHAR(100)  DEFAULT NULL,
    `ALTERNATE NUMBER`    VARCHAR(20)   DEFAULT NULL,
    -- Location
    `LATITUDE`            DECIMAL(10,7) DEFAULT NULL,
    `LONGITUDE`           DECIMAL(10,7) DEFAULT NULL,
    -- Bank details
    `BANK_NAME`           VARCHAR(64)   DEFAULT NULL,
    `BANK_BRANCH_NUMBER`  VARCHAR(64)   DEFAULT NULL
                          COMMENT 'Branch IFSC or branch code',
    `BANK_ACCOUNT_NAME`   VARCHAR(64)   DEFAULT NULL
                          COMMENT 'Name as it appears on the bank account',
    `BANK_ACCOUNT_NUMBER` VARCHAR(64)   DEFAULT NULL,
    `BANK_SWIFT_CODE`     VARCHAR(64)   DEFAULT NULL,
    -- Misc
    `LOGO_PATH`           VARCHAR(255)  DEFAULT NULL
                          COMMENT 'Company/group logo for reports and dashboards',
    `NOTES`               TEXT          DEFAULT NULL,
    `ENABLED`             TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`          DATETIME      DEFAULT NULL,
    `CREATED_BY`          INT           DEFAULT NULL,
    `UPDATED_ON`          DATETIME      DEFAULT NULL,
    `UPDATED_BY`          INT           DEFAULT NULL,
    PRIMARY KEY (`USER_ID`),
    KEY `FK_USER_LOGIN_idx` (`LOGIN_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='User profile — farmer (individual/company/joint group) or supplier';

-- =============================================================================
-- DOMAIN 2 — FARM & POND STRUCTURE
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 04 — FARM_T
-- PURPOSE : Administrative grouping of ponds under one farm entity.
--           WATER_SOURCE removed — moved to POND_T.
--           A farm may contain ponds at different physical locations.
-- -----------------------------------------------------------------------------
CREATE TABLE `FARM_T` (
    `FARM_ID`          INT           NOT NULL AUTO_INCREMENT,
    `USER_ID`          INT           NOT NULL
                       COMMENT 'FK to USER_T — the farmer who owns this farm',
    `FARM_NAME`        VARCHAR(100)  NOT NULL,
    `FARM_TYPE`        VARCHAR(45)   DEFAULT NULL
                       COMMENT 'POND_FARM / RAS / SEA_CAGE / MIXED',
    `ADDRESS`          VARCHAR(255)  DEFAULT NULL
                       COMMENT 'Primary postal address of the farm',
    `LATITUDE`         DECIMAL(10,7) DEFAULT NULL
                       COMMENT 'GPS of farm headquarters or main gate',
    `LONGITUDE`        DECIMAL(10,7) DEFAULT NULL,
    `TOTAL_AREA_ACRE`  DECIMAL(12,2) DEFAULT NULL
                       COMMENT 'Total land or water area of the farm in acres',
    `LICENCE_NUMBER`   VARCHAR(64)   DEFAULT NULL
                       COMMENT 'Aquaculture licence number from regulatory authority',
    `LICENCE_EXPIRY`   DATE          DEFAULT NULL
                       COMMENT 'Licence expiry date — system alerts before this date',
    `NOTES`            TEXT          DEFAULT NULL,
    `ENABLED`          TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`       DATETIME      DEFAULT NULL,
    `CREATED_BY`       INT           DEFAULT NULL,
    `UPDATED_ON`       DATETIME      DEFAULT NULL,
    `UPDATED_BY`       INT           DEFAULT NULL,
    PRIMARY KEY (`FARM_ID`),
    KEY `FK_FARM_USER_idx` (`USER_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Farm entity — administrative grouping of ponds under one owner';

-- -----------------------------------------------------------------------------
-- TABLE 05 — POND_T  ⭐ OPERATIONAL HUB
-- PURPOSE : The central operational entity. Every fish, sensor, staff task,
--           medical record, and housekeeping task connects through POND_ID.
--           WATER_SOURCE added here as SET (checkbox) type.
--           ADDRESS added. POND_CODE, CONSTRUCTION_DATE, WATER_CAPACITY_L removed.
--           POND_TYPE drives business rules: PUBLIC vs PRIVATE (OWNED/LEASED).
--           Lease details moved to POND_LEASE_T (supports lease history).
--           Permit details moved to POND_PUBLIC_PERMIT_T (supports permit history).
-- -----------------------------------------------------------------------------
CREATE TABLE `POND_T` (
    `POND_ID`              INT           NOT NULL AUTO_INCREMENT,
    `FARM_ID`              INT           NOT NULL
                           COMMENT 'FK to FARM_T — which farm this pond belongs to',
    `POND_NAME`            VARCHAR(100)  NOT NULL
                           COMMENT 'Human name e.g. Pond A / North Tank / Hatchery 1',
    -- Location
    `ADDRESS`              VARCHAR(255)  DEFAULT NULL
                           COMMENT 'Physical address of this pond (may differ from farm address)',
    `LATITUDE`             DECIMAL(10,7) DEFAULT NULL
                           COMMENT 'GPS coordinates of this specific pond',
    `LONGITUDE`            DECIMAL(10,7) DEFAULT NULL,
    -- Physical attributes
    `AREA_ACRE`            DECIMAL(12,2) DEFAULT NULL
                           COMMENT 'Surface area of this pond in acres',
    `DEPTH_METERS`         DECIMAL(6,2)  DEFAULT NULL
                           COMMENT 'Maximum depth of this pond in metres',
    -- Water source (SET = checkbox — multiple sources allowed)
    `WATER_SOURCE`         SET('RIVER','BOREHOLE','SEA','MUNICIPAL','RAINWATER','CANAL','RECYCLED')
                           DEFAULT NULL
                           COMMENT 'One or more water sources — stored as checkbox (SET type)',
    -- Ownership classification
    `POND_TYPE`            ENUM('PUBLIC','PRIVATE') NOT NULL DEFAULT 'PRIVATE'
                           COMMENT 'PUBLIC = shared water body / PRIVATE = exclusively farm-controlled',
    `OWNERSHIP_TYPE`       ENUM('OWNED','LEASED')   DEFAULT NULL
                           COMMENT 'Only populated when POND_TYPE = PRIVATE',
    -- Live stock count
    `CURRENT_FISH_COUNT`   INT           NOT NULL DEFAULT 0
                           COMMENT 'Live fish count — updated automatically by fish operations',
    `NOTES`                TEXT          DEFAULT NULL,
    `ENABLED`              TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`           DATETIME      DEFAULT NULL,
    `CREATED_BY`           INT           DEFAULT NULL,
    `UPDATED_ON`           DATETIME      DEFAULT NULL,
    `UPDATED_BY`           INT           DEFAULT NULL,
    PRIMARY KEY (`POND_ID`),
    UNIQUE KEY `UQ_POND_FARM_NAME` (`FARM_ID`, `POND_NAME`),
    KEY `FK_POND_FARM_idx` (`FARM_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Pond entity — operational hub. Lease → POND_LEASE_T / Permit → POND_PUBLIC_PERMIT_T';

-- -----------------------------------------------------------------------------
-- TABLE 05a — POND_LEASE_T
-- PURPOSE : Dedicated lease agreement table for ponds with OWNERSHIP_TYPE = LEASED.
--           Supports full lease history — multiple leases per pond (renewals,
--           different lessors over time). Only the row with LEASE_STATUS = ACTIVE
--           is the current lease. Previous leases are EXPIRED / TERMINATED / RENEWED.
--           Extracted from POND_T to enable proper normalization and history tracking.
-- -----------------------------------------------------------------------------
CREATE TABLE `POND_LEASE_T` (
    `LEASE_ID`               INT           NOT NULL AUTO_INCREMENT,
    `POND_ID`                INT           NOT NULL
                             COMMENT 'FK to POND_T — which pond this lease agreement is for',
    -- Lessor (landlord) details
    `LESSOR_NAME`            VARCHAR(100)  NOT NULL
                             COMMENT 'Full name of the landlord/entity leasing this pond',
    `LESSOR_CONTACT`         VARCHAR(20)   DEFAULT NULL
                             COMMENT 'Lessor phone number',
    `LESSOR_EMAIL`           VARCHAR(100)  DEFAULT NULL
                             COMMENT 'Lessor email address for communication',
    `LESSOR_ADDRESS`         VARCHAR(255)  DEFAULT NULL
                             COMMENT 'Lessor postal address for legal correspondence',
    -- Lease period
    `LEASE_START_DATE`       DATE          NOT NULL
                             COMMENT 'Date when the lease agreement begins',
    `LEASE_END_DATE`         DATE          NOT NULL
                             COMMENT 'Date when the lease agreement expires',
    -- Financial
    `LEASE_AMOUNT`           DECIMAL(15,2) NOT NULL
                             COMMENT 'Cost per payment period — amount paid to lessor',
    `LEASE_CURRENCY`         CHAR(3)       NOT NULL DEFAULT 'INR'
                             COMMENT 'Currency code for lease payment',
    `PAYMENT_FREQUENCY`      ENUM('MONTHLY','QUARTERLY','HALF_YEARLY','YEARLY','ONE_TIME') NOT NULL DEFAULT 'YEARLY'
                             COMMENT 'How often lease payment is made to the lessor',
    -- Status and tracking
    `LEASE_STATUS`           ENUM('ACTIVE','EXPIRED','TERMINATED','RENEWED') NOT NULL DEFAULT 'ACTIVE'
                             COMMENT 'ACTIVE = current lease / EXPIRED = past end date / TERMINATED = ended early / RENEWED = replaced by new lease',
    `RENEWAL_REMINDER_DATE`  DATE          DEFAULT NULL
                             COMMENT 'System sends alert on this date to remind about upcoming lease renewal',
    -- Documentation
    `LEASE_DOCUMENT_PATH`    VARCHAR(255)  DEFAULT NULL
                             COMMENT 'File path or URL to scanned signed lease agreement document',
    `NOTES`                  TEXT          DEFAULT NULL,
    `ENABLED`                TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`             DATETIME      DEFAULT NULL,
    `CREATED_BY`             INT           DEFAULT NULL,
    `UPDATED_ON`             DATETIME      DEFAULT NULL,
    `UPDATED_BY`             INT           DEFAULT NULL,
    PRIMARY KEY (`LEASE_ID`),
    KEY `FK_LEASE_POND_idx`        (`POND_ID`),
    KEY `IDX_LEASE_STATUS`         (`LEASE_STATUS`),
    KEY `IDX_LEASE_END_DATE`       (`LEASE_END_DATE`),
    KEY `IDX_LEASE_REMINDER_DATE`  (`RENEWAL_REMINDER_DATE`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Pond lease agreements — full history. Multiple leases per pond. Only ACTIVE = current.';

-- -----------------------------------------------------------------------------
-- TABLE 05b — POND_PUBLIC_PERMIT_T
-- PURPOSE : Regulatory permits for public water body usage.
--           Supports multiple permits per pond — different types, different
--           regulatory bodies, renewals over time.
--           Only populated when POND_T.POND_TYPE = PUBLIC.
--           Extracted from POND_T to enable proper normalization and history tracking.
-- -----------------------------------------------------------------------------
CREATE TABLE `POND_PUBLIC_PERMIT_T` (
    `PERMIT_ID`              INT           NOT NULL AUTO_INCREMENT,
    `POND_ID`                INT           NOT NULL
                             COMMENT 'FK to POND_T — which public water body this permit authorises use of',
    -- Permit identification
    `PERMIT_NUMBER`          VARCHAR(64)   NOT NULL
                             COMMENT 'Official permit reference number issued by regulatory authority',
    `PERMIT_TYPE`            ENUM('FISHING','WATER_USE','ENVIRONMENTAL','AQUACULTURE','OTHER') NOT NULL DEFAULT 'AQUACULTURE'
                             COMMENT 'Category of regulatory permit',
    -- Issuing authority
    `ISSUING_AUTHORITY`      VARCHAR(150)  DEFAULT NULL
                             COMMENT 'Government body or regulatory agency that issued this permit',
    -- Dates
    `ISSUE_DATE`             DATE          DEFAULT NULL
                             COMMENT 'Date when the permit was officially granted',
    `EXPIRY_DATE`            DATE          NOT NULL
                             COMMENT 'Date when the permit expires — system alerts before this date',
    -- Status
    `PERMIT_STATUS`          ENUM('ACTIVE','EXPIRED','REVOKED','SUSPENDED') NOT NULL DEFAULT 'ACTIVE'
                             COMMENT 'ACTIVE = valid / EXPIRED = past expiry / REVOKED = cancelled by authority / SUSPENDED = temporarily invalid',
    `RENEWAL_REMINDER_DATE`  DATE          DEFAULT NULL
                             COMMENT 'System sends alert on this date to remind about upcoming permit renewal',
    -- Financial
    `PERMIT_FEE`             DECIMAL(12,2) DEFAULT NULL
                             COMMENT 'Fee paid to obtain or renew this permit',
    `FEE_CURRENCY`           CHAR(3)       DEFAULT 'INR'
                             COMMENT 'Currency code for permit fee',
    -- Documentation
    `PERMIT_DOCUMENT_PATH`   VARCHAR(255)  DEFAULT NULL
                             COMMENT 'File path or URL to scanned permit document',
    `NOTES`                  TEXT          DEFAULT NULL,
    `ENABLED`                TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`             DATETIME      DEFAULT NULL,
    `CREATED_BY`             INT           DEFAULT NULL,
    `UPDATED_ON`             DATETIME      DEFAULT NULL,
    `UPDATED_BY`             INT           DEFAULT NULL,
    PRIMARY KEY (`PERMIT_ID`),
    KEY `FK_PERMIT_POND_idx`        (`POND_ID`),
    KEY `IDX_PERMIT_STATUS`         (`PERMIT_STATUS`),
    KEY `IDX_PERMIT_EXPIRY_DATE`    (`EXPIRY_DATE`),
    KEY `IDX_PERMIT_REMINDER_DATE`  (`RENEWAL_REMINDER_DATE`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Regulatory permits for public water body usage — full history with multi-type support';

-- =============================================================================
-- DOMAIN 3 — FISH DATA
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 06 — FISH_SPECIES_T
-- PURPOSE : Reference catalogue for all species farmed.
--           AVG_TIME_TO_HALF_KG and AVG_TIME_TO_ONE_KG added as requested.
--           These two columns define the expected growth milestones per species.
-- -----------------------------------------------------------------------------
CREATE TABLE `FISH_SPECIES_T` (
    `SPECIES_ID`              INT          NOT NULL AUTO_INCREMENT,
    `COMMON_NAME`             VARCHAR(100) NOT NULL
                              COMMENT 'e.g. Nile Tilapia — must be unique',
    `SCIENTIFIC_NAME`         VARCHAR(100) DEFAULT NULL UNIQUE
                              COMMENT 'e.g. Oreochromis niloticus — for regulatory submissions',
    -- Growth milestones (NEW)
    `AVG_TIME_TO_HALF_KG`     INT          DEFAULT NULL
                              COMMENT 'Average days from spawn to reach 0.5 kg',
    `AVG_TIME_TO_ONE_KG`      INT          DEFAULT NULL
                              COMMENT 'Average days from spawn to reach 1.0 kg',
    `AVG_DAYS_TO_MARKET`      INT          DEFAULT NULL
                              COMMENT 'Average days from spwan to market-ready size',
    -- Optimal water parameters (links to sensor alert thresholds)
    `OPTIMAL_TEMP_MIN`        DECIMAL(5,2) DEFAULT NULL  COMMENT 'Min safe temperature °C',
    `OPTIMAL_TEMP_MAX`        DECIMAL(5,2) DEFAULT NULL  COMMENT 'Max safe temperature °C',
    `OPTIMAL_PH_MIN`          DECIMAL(4,2) DEFAULT NULL,
    `OPTIMAL_PH_MAX`          DECIMAL(4,2) DEFAULT NULL,
    `OPTIMAL_DO_MIN`          DECIMAL(5,2) DEFAULT NULL  COMMENT 'Min dissolved oxygen mg/L',
    `NOTES`                   TEXT         DEFAULT NULL,
    `ENABLED`                 TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`              DATETIME     DEFAULT NULL,
    `CREATED_BY`              INT          DEFAULT NULL,
    `UPDATED_ON`              DATETIME     DEFAULT NULL,
    `UPDATED_BY`              INT          DEFAULT NULL,
    PRIMARY KEY (`SPECIES_ID`),
    UNIQUE KEY `UQ_SPECIES_COMMON_NAME` (`COMMON_NAME`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Fish species reference — growth milestones and optimal water parameters';

-- -----------------------------------------------------------------------------
-- TABLE 07 — FISH_T
-- PURPOSE : Individual fish records — big fish only (fingerlings on hold).
--           PLACE_OF_INTRODUCTION added.
--           CURRENT_WEIGHT_G and CURRENT_SIZE_CM removed (tracked in records table).
--           ENTRY_DATETIME kept — enables 4-hour batch window query when activated.
-- -----------------------------------------------------------------------------
CREATE TABLE `FISH_T` (
    `FISH_ID`               INT           NOT NULL AUTO_INCREMENT,
    `POND_ID`               INT           NOT NULL
                            COMMENT 'FK to POND_T — which pond this fish lives in',
    `SPECIES_ID`            INT           NOT NULL
                            COMMENT 'FK to FISH_SPECIES_T',
    `SUPPLIER_ID`           INT           DEFAULT NULL
                            COMMENT 'FK to USER_T where role = SUPPLIER — traceability to source',
    -- Identification
    `TAG_ID`                VARCHAR(50)   DEFAULT NULL
                            COMMENT 'Physical RFID/PIT tag number — optional for big fish',
    -- Introduction details
    `PLACE_OF_INTRODUCTION` VARCHAR(255)  DEFAULT NULL
                            COMMENT 'Where this fish was sourced from e.g. hatchery name and location',
    `DATE_OF_BIRTH`         DATE          DEFAULT NULL
                            COMMENT 'Actual or estimated date of birth',
    `DATE_OF_INTRODUCTION`  DATE          NOT NULL
                            COMMENT 'Date this fish entered this pond',
    `ENTRY_DATETIME`        DATETIME      DEFAULT NULL
                            COMMENT 'Precise timestamp of pond entry — used for 4-hour batch window query',
    -- Status
    `GENDER`                ENUM('MALE','FEMALE','UNKNOWN') NOT NULL DEFAULT 'UNKNOWN',
    `CURRENT_STATUS`        ENUM('ALIVE','CULLED','SOLD','DECEASED','TRANSFERRED')
                            NOT NULL DEFAULT 'ALIVE',
    -- Culling details
    `DATE_OF_CULLING`       DATE          DEFAULT NULL
                            COMMENT 'Date fish was harvested or removed',
    `CULLING_REASON`        VARCHAR(100)  DEFAULT NULL
                            COMMENT 'Harvest / Disease / Undersize / Natural / Transferred',
    `CULLING_WEIGHT_G`      DECIMAL(8,2)  DEFAULT NULL
                            COMMENT 'Final weight at point of culling in grams',
    `NOTES`                 TEXT          DEFAULT NULL,
    `ENABLED`               TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`            DATETIME      DEFAULT NULL,
    `CREATED_BY`            INT           DEFAULT NULL,
    `UPDATED_ON`            DATETIME      DEFAULT NULL,
    `UPDATED_BY`            INT           DEFAULT NULL,
    PRIMARY KEY (`FISH_ID`),
    UNIQUE KEY `UQ_TAG_ID` (`TAG_ID`),
    KEY `FK_FISH_POND_idx`     (`POND_ID`),
    KEY `FK_FISH_SPECIES_idx`  (`SPECIES_ID`),
    KEY `FK_FISH_SUPPLIER_idx` (`SUPPLIER_ID`),
    KEY `IDX_FISH_ENTRY_TIME`  (`ENTRY_DATETIME`)
    COMMENT 'Index on ENTRY_DATETIME enables fast 4-hour batch window queries'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Individual fish records — big fish only. Fingerling batch logic on hold.';

-- -----------------------------------------------------------------------------
-- TABLE 08 — FISH_REPORT_T
-- PURPOSE : Weekly auto-generated summary report per pond.
--           FEED_CONSUMED_KG removed as requested.
--           Count of fish retained. Rest of columns kept as designed.
-- -----------------------------------------------------------------------------
CREATE TABLE `FISH_REPORT_T` (
    `REPORT_ID`            INT           NOT NULL AUTO_INCREMENT,
    `POND_ID`              INT           NOT NULL
                           COMMENT 'FK to POND_T — report is for this pond',
    `REPORT_WEEK_START`    DATE          NOT NULL
                           COMMENT 'Monday of the report week',
    `REPORT_WEEK_END`      DATE          NOT NULL
                           COMMENT 'Sunday of the report week',
    -- Stock counts
    `FISH_COUNT_START`     INT           DEFAULT NULL
                           COMMENT 'Fish count at start of this week',
    `FISH_COUNT_END`       INT           DEFAULT NULL
                           COMMENT 'Fish count at end of this week',
    `MORTALITY_THIS_WEEK`  INT           NOT NULL DEFAULT 0
                           COMMENT 'Total fish deaths recorded during this week',
    -- Growth metrics
    `AVG_WEIGHT_G`         DECIMAL(8,2)  DEFAULT NULL
                           COMMENT 'Average fish weight in grams this week',
    `AVG_SIZE_CM`          DECIMAL(6,2)  DEFAULT NULL
                           COMMENT 'Average fish length in cm this week',
    -- Report metadata
    `GENERATED_ON`         DATETIME      DEFAULT NULL
                           COMMENT 'Timestamp when this report was auto-generated',
    `GENERATED_BY`         VARCHAR(50)   DEFAULT 'SYSTEM'
                           COMMENT 'LOGIN_ID or SYSTEM if generated by scheduled job',
    `NOTES`                TEXT          DEFAULT NULL,
    `CREATED_ON`           DATETIME      DEFAULT NULL,
    `CREATED_BY`           INT           DEFAULT NULL,
    `UPDATED_ON`           DATETIME      DEFAULT NULL,
    `UPDATED_BY`           INT           DEFAULT NULL,
    PRIMARY KEY (`REPORT_ID`),
    KEY `FK_REPORT_POND_idx`  (`POND_ID`),
    KEY `IDX_REPORT_WEEK`     (`REPORT_WEEK_START`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Weekly auto-generated fish stock and health summary per pond';

-- =============================================================================
-- DOMAIN 4 — STAFF & TASK MANAGEMENT
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 09 — STAFF_T
-- PURPOSE : All farm staff — workers, supervisors, managers.
--           Self-referencing hierarchy via SUPERVISOR_ID.
--           Bank details added as requested.
-- -----------------------------------------------------------------------------
CREATE TABLE `STAFF_T` (
    `STAFF_ID`            INT          NOT NULL AUTO_INCREMENT,
    `FARM_ID`             INT          NOT NULL
                          COMMENT 'FK to FARM_T — which farm this staff member works at',
    `LOGIN_ID`            INT          DEFAULT NULL
                          COMMENT 'FK to LOGIN_T — if this staff member has system access',
    -- Personal details
    `FIRST_NAME`          VARCHAR(45)  NOT NULL,
    `LAST_NAME`           VARCHAR(45)  DEFAULT NULL,
    `STAFF_TYPE`          ENUM('WORKER','SUPERVISOR','MANAGER') NOT NULL DEFAULT 'WORKER'
                          COMMENT 'Hierarchy level of this staff member',
    `DESIGNATION`         VARCHAR(100) DEFAULT NULL
                          COMMENT 'Job title e.g. Pond Technician / Feed Manager',
    -- Hierarchy (self-reference)
    `SUPERVISOR_ID`       INT          DEFAULT NULL
                          COMMENT 'FK to STAFF_T — who directly manages this person. NULL = top of chain',
    -- Contact
    `CONTACT_NUMBER`      VARCHAR(20)  DEFAULT NULL,
    `EMAIL`               VARCHAR(100) DEFAULT NULL,
    `ADDRESS`             VARCHAR(255) DEFAULT NULL,
    -- Employment
    `JOIN_DATE`           DATE         DEFAULT NULL
                          COMMENT 'Date this staff member started working',
    `AADHAAR_ID`          VARCHAR(20)  DEFAULT NULL
                          COMMENT 'Aadhaar card number for staff KYC',
    -- Bank details (for salary payments)
    `BANK_NAME`           VARCHAR(64)  DEFAULT NULL,
    `BANK_BRANCH_NUMBER`  VARCHAR(64)  DEFAULT NULL
                          COMMENT 'Branch IFSC or branch code for salary transfer',
    `BANK_ACCOUNT_NAME`   VARCHAR(64)  DEFAULT NULL
                          COMMENT 'Account holder name as registered with bank',
    `BANK_ACCOUNT_NUMBER` VARCHAR(64)  DEFAULT NULL,
    `BANK_SWIFT_CODE`     VARCHAR(64)  DEFAULT NULL,
    `NOTES`               TEXT         DEFAULT NULL,
    `ENABLED`             TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`          DATETIME     DEFAULT NULL,
    `CREATED_BY`          INT          DEFAULT NULL,
    `UPDATED_ON`          DATETIME     DEFAULT NULL,
    `UPDATED_BY`          INT          DEFAULT NULL,
    PRIMARY KEY (`STAFF_ID`),
    UNIQUE KEY `UQ_STAFF_FARM_MOBILE` (`FARM_ID`, `FIRST_NAME`, `CONTACT_NUMBER`),
    KEY `FK_STAFF_FARM_idx`       (`FARM_ID`),
    KEY `FK_STAFF_LOGIN_idx`      (`LOGIN_ID`),
    KEY `FK_STAFF_SUPERVISOR_idx` (`SUPERVISOR_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='All farm staff with self-referencing supervisor hierarchy and bank details';

-- -----------------------------------------------------------------------------
-- TABLE 10 — JOB_T
-- PURPOSE : Master catalogue of all possible job types.
--           Designed for scalability — new jobs added as rows, never schema changes.
--           STAFF assign jobs from this master list via HOUSEKEEPING_T.
-- -----------------------------------------------------------------------------
CREATE TABLE `JOB_T` (
    `JOB_ID`            INT          NOT NULL AUTO_INCREMENT,
    `JOB_NAME`          VARCHAR(100) NOT NULL
                        COMMENT 'e.g. Daily Feeding / Net Cleaning / Water Testing / Fish Counting',
    `JOB_CATEGORY`      VARCHAR(50)  DEFAULT NULL
                        COMMENT 'FEEDING / MAINTENANCE / MEDICAL / COUNTING / CLEANING / SECURITY / OTHER',
    `JOB_DESCRIPTION`   TEXT         DEFAULT NULL
                        COMMENT 'Full description of what this job involves',
    `ESTIMATED_HOURS`   DECIMAL(4,1) DEFAULT NULL
                        COMMENT 'Typical time to complete this job in hours',
    `FREQUENCY`         VARCHAR(20)  DEFAULT NULL
                        COMMENT 'DAILY / WEEKLY / MONTHLY / FORTNIGHTLY / AS_NEEDED',
    `REQUIRES_CHEMICALS` TINYINT     NOT NULL DEFAULT 0
                        COMMENT '1 = this job involves chemical usage — CHEMICALS_USED must be filled',
    `REQUIRES_VERIFICATION` TINYINT  NOT NULL DEFAULT 1
                        COMMENT '1 = supervisor sign-off required after completion',
    `NOTES`             TEXT         DEFAULT NULL,
    `ENABLED`           TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`        DATETIME     DEFAULT NULL,
    `CREATED_BY`        INT          DEFAULT NULL,
    `UPDATED_ON`        DATETIME     DEFAULT NULL,
    `UPDATED_BY`        INT          DEFAULT NULL,
    PRIMARY KEY (`JOB_ID`),
    UNIQUE KEY `UQ_JOB_NAME` (`JOB_NAME`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Master job catalogue — scalable, add new jobs as rows without schema changes';

-- -----------------------------------------------------------------------------
-- TABLE 11 — HOUSEKEEPING_T  (MERGED: STAFF_JOB_T + HOUSEKEEPING_T)
-- PURPOSE : Single unified table for ALL task assignments and completions.
--           Covers job assignments, housekeeping, feeding, maintenance,
--           equipment checks — every task in one place.
--           Three-person accountability: assigned by / completed by / verified by.
-- -----------------------------------------------------------------------------
CREATE TABLE `HOUSEKEEPING_T` (
    `HK_ID`              INT          NOT NULL AUTO_INCREMENT,
    `POND_ID`            INT          DEFAULT NULL
                         COMMENT 'FK to POND_T — which pond this task is for',
    `FARM_ID`            INT          NOT NULL
                         COMMENT 'FK to FARM_T — which farm (for farm-wide tasks)',
    -- What is the task
    `JOB_ID`             INT          DEFAULT NULL
                         COMMENT 'FK to JOB_T — type of job from master catalogue',
    `TASK_TYPE`          VARCHAR(50)  DEFAULT NULL
                         COMMENT 'FEEDING / MAINTENANCE / MEDICAL / COUNTING / CLEANING / EQUIPMENT / SECURITY / GENERAL',
    `TASK_DETAIL`        TEXT         DEFAULT NULL
                         COMMENT 'Full description of what must be done for this specific assignment',
    `AREA`               VARCHAR(100) DEFAULT NULL
                         COMMENT 'Specific location e.g. North Bank / Feed Store / Pump Room / Inlet',
    -- Assignment
    `ASSIGNED_TO`        INT          DEFAULT NULL
                         COMMENT 'FK to STAFF_T — staff member who must perform this task',
    `ASSIGNED_BY`        INT          DEFAULT NULL
                         COMMENT 'FK to STAFF_T — supervisor who created this assignment',
    `ASSIGNED_DATE`      DATE         DEFAULT NULL
                         COMMENT 'Date this task was assigned',
    `DUE_DATE`           DATE         DEFAULT NULL
                         COMMENT 'Deadline by which this task must be completed',
    -- Chemical usage (for housekeeping and maintenance tasks)
    `CHEMICALS_USED`     VARCHAR(255) DEFAULT NULL
                         COMMENT 'Product name + quantity + concentration e.g. Calcium Hypochlorite 200g/100L. NULL if no chemicals.',
    -- Completion
    `COMPLETED`          TINYINT      NOT NULL DEFAULT 0
                         COMMENT '0 = pending / 1 = completed',
    `COMPLETED_BY`       INT          DEFAULT NULL
                         COMMENT 'FK to STAFF_T — may differ from ASSIGNED_TO if task was reassigned',
    `COMPLETED_ON`       DATETIME     DEFAULT NULL
                         COMMENT 'Exact timestamp when task was marked complete',
    `COMPLETION_NOTES`   TEXT         DEFAULT NULL
                         COMMENT 'What was actually done — staff notes on completion',
    -- Verification (supervisor sign-off)
    `VERIFIED_BY`        INT          DEFAULT NULL
                         COMMENT 'FK to STAFF_T — supervisor who verified completion',
    `VERIFIED_ON`        DATETIME     DEFAULT NULL
                         COMMENT 'Timestamp of supervisor verification',
    `NOTES`              TEXT         DEFAULT NULL,
    `CREATED_ON`         DATETIME     DEFAULT NULL,
    `CREATED_BY`         INT          DEFAULT NULL,
    `UPDATED_ON`         DATETIME     DEFAULT NULL,
    `UPDATED_BY`         INT          DEFAULT NULL,
    PRIMARY KEY (`HK_ID`),
    KEY `FK_HK_POND_idx`        (`POND_ID`),
    KEY `FK_HK_FARM_idx`        (`FARM_ID`),
    KEY `FK_HK_JOB_idx`         (`JOB_ID`),
    KEY `FK_HK_ASSIGNED_TO_idx` (`ASSIGNED_TO`),
    KEY `FK_HK_ASSIGNED_BY_idx` (`ASSIGNED_BY`),
    KEY `FK_HK_COMPLETED_BY_idx`(`COMPLETED_BY`),
    KEY `FK_HK_VERIFIED_BY_idx` (`VERIFIED_BY`),
    KEY `IDX_HK_DUE_DATE`       (`DUE_DATE`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Unified task table — job assignments + housekeeping merged. Three-person accountability.';

-- =============================================================================
-- DOMAIN 5 — IoT DEVICES & SENSORS
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 12 — DEVICE_T
-- PURPOSE : Physical IoT gateway installed at a pond.
--           POND_ID, FACTORY_ID, FIRMWARE_VERSION, USER_ID all present.
-- -----------------------------------------------------------------------------
CREATE TABLE `DEVICE_T` (
    `DEVICE_ID`          INT           NOT NULL AUTO_INCREMENT,
    `POND_ID`            INT           NOT NULL
                         COMMENT 'FK to POND_T — device is installed at this pond',
    `USER_ID`            INT           DEFAULT NULL
                         COMMENT 'FK to USER_T — user (farmer) who owns this device',
    `FACTORY_ID`         VARCHAR(45)   NOT NULL
                         COMMENT 'Hardware serial number from manufacturer — must be unique',
    `DEVICE_ALIAS`       VARCHAR(100)  DEFAULT NULL
                         COMMENT 'Human-readable name e.g. Pond A Gateway',
    `LATITUDE`           DECIMAL(10,7) DEFAULT NULL
                         COMMENT 'Exact GPS of physical device installation point',
    `LONGITUDE`          DECIMAL(10,7) DEFAULT NULL,
    `INSTALLATION_DATE`  DATE          DEFAULT NULL,
    `LAST_REPORTED_ON`   DATETIME      DEFAULT NULL
                         COMMENT 'Last data transmission — used to detect offline devices',
    `FIRMWARE_VERSION`   VARCHAR(20)   DEFAULT NULL
                         COMMENT 'Software version currently running on this device',
    `ENABLED`            TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`         DATETIME      DEFAULT NULL,
    `CREATED_BY`         INT           DEFAULT NULL,
    `UPDATED_ON`         DATETIME      DEFAULT NULL,
    `UPDATED_BY`         INT           DEFAULT NULL,
    PRIMARY KEY (`DEVICE_ID`),
    UNIQUE KEY `UQ_FACTORY_ID` (`FACTORY_ID`),
    KEY `FK_DEVICE_POND_idx` (`POND_ID`),
    KEY `FK_DEVICE_USER_idx` (`USER_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='IoT gateway device installed at a specific pond location';

-- -----------------------------------------------------------------------------
-- TABLE 13 — SENSOR_AREA_T
-- PURPOSE : Defines WHERE inside the pond a sensor is physically positioned.
--           Enables multiple sensors of the same type at different locations.
--           e.g. Temperature at upper surface, mid column, and bottom layer.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_AREA_T` (
    `AREA_ID`                INT          NOT NULL AUTO_INCREMENT,
    `AREA_NAME`              VARCHAR(100) NOT NULL
                             COMMENT 'e.g. Upper Surface / Mid Water Column / Bottom Layer / Inlet / Outlet',
    `AREA_DESCRIPTION`       TEXT         DEFAULT NULL
                             COMMENT 'Full explanation of this measurement position',
    `VERTICAL_POSITION`      ENUM('SURFACE','MID','BOTTOM','CUSTOM') DEFAULT NULL
                             COMMENT 'Vertical placement relative to water surface',
    `DEPTH_FROM_SURFACE_CM`  DECIMAL(8,2) DEFAULT NULL
                             COMMENT 'How many cm below the water surface this sensor is placed',
    `HORIZONTAL_POSITION`    ENUM('CENTRE','NORTH','SOUTH','EAST','WEST','INLET','OUTLET','CUSTOM')
                             DEFAULT NULL
                             COMMENT 'Horizontal placement within the pond',
    `NOTES`                  TEXT         DEFAULT NULL,
    `ENABLED`                TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`             DATETIME     DEFAULT NULL,
    `CREATED_BY`             INT          DEFAULT NULL,
    `UPDATED_ON`             DATETIME     DEFAULT NULL,
    `UPDATED_BY`             INT          DEFAULT NULL,
    PRIMARY KEY (`AREA_ID`),
    UNIQUE KEY `UQ_AREA_NAME` (`AREA_NAME`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Sensor position catalogue — WHERE inside the pond a sensor probe is placed';

-- -----------------------------------------------------------------------------
-- TABLE 14 — SENSOR_TYPE_T
-- PURPOSE : Master list of sensor measurement types and their units.
--           Written ONCE per type. Referenced many times in SENSOR_REF_T.
--           Eliminates redundancy — "Temperature" and "°C" stored once only.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_TYPE_T` (
    `SENSOR_TYPE_ID`     INT          NOT NULL AUTO_INCREMENT,
    `SENSOR_TYPE_NAME`   VARCHAR(100) NOT NULL
                         COMMENT 'e.g. Temperature / Dissolved Oxygen / pH / Salinity',
    `UNIT`               VARCHAR(20)  DEFAULT NULL
                         COMMENT 'Measurement unit e.g. °C / mg/L / pH / PSU / NTU / ppm / cm',
    `DESCRIPTION`        TEXT         DEFAULT NULL
                         COMMENT 'What this sensor measures and why it matters for fish farming',
    `MIN_POSSIBLE_VALUE` DECIMAL(10,4) DEFAULT NULL
                         COMMENT 'Physically lowest possible reading for this sensor type',
    `MAX_POSSIBLE_VALUE` DECIMAL(10,4) DEFAULT NULL
                         COMMENT 'Physically highest possible reading for this sensor type',
    `ENABLED`            TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`         DATETIME     DEFAULT NULL,
    `CREATED_BY`         INT          DEFAULT NULL,
    `UPDATED_ON`         DATETIME     DEFAULT NULL,
    `UPDATED_BY`         INT          DEFAULT NULL,
    PRIMARY KEY (`SENSOR_TYPE_ID`),
    UNIQUE KEY `UQ_SENSOR_TYPE_NAME` (`SENSOR_TYPE_NAME`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Sensor type master list — what is measured and in what unit. Written once, referenced many times.';

-- -----------------------------------------------------------------------------
-- TABLE 15 — SENSOR_REF_T
-- PURPOSE : Registers every physical sensor probe installed on a device.
--           References SENSOR_TYPE_T (what it measures) and
--           SENSOR_AREA_T (where it is positioned in the pond).
--           Calibration tracking added for regulatory compliance.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_REF_T` (
    `SENSOR_ID`           INT          NOT NULL AUTO_INCREMENT,
    `DEVICE_ID`           INT          NOT NULL
                          COMMENT 'FK to DEVICE_T — which gateway this probe is connected to',
    `SENSOR_TYPE_ID`      INT          NOT NULL
                          COMMENT 'FK to SENSOR_TYPE_T — what this probe measures',
    `SENSOR_AREA_ID`      INT          NOT NULL
                          COMMENT 'FK to SENSOR_AREA_T — where in the pond this probe is placed',
    `SENSOR_NAME`         VARCHAR(100) NOT NULL
                          COMMENT 'Human-readable name for this specific probe e.g. Pond A Upper Surface Temperature',
    `FACTORY_SENSOR_ID`   VARCHAR(45)  DEFAULT NULL
                          COMMENT 'Physical probe serial number from manufacturer',
    `INSTALLATION_DATE`   DATE         DEFAULT NULL
                          COMMENT 'When this specific probe was installed',
 --    `LAST_CALIBRATED`     DATE         DEFAULT NULL
--                           COMMENT 'Date of last calibration — alerts when overdue',
--     `NEXT_CALIBRATION`    DATE         DEFAULT NULL
--                           COMMENT 'Scheduled next calibration date',
    `ENABLED`             TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`          DATETIME     DEFAULT NULL,
    `CREATED_BY`          INT          DEFAULT NULL,
    `UPDATED_ON`          DATETIME     DEFAULT NULL,
    `UPDATED_BY`          INT          DEFAULT NULL,
    PRIMARY KEY (`SENSOR_ID`),
    KEY `FK_SENSOR_REF_DEVICE_idx`      (`DEVICE_ID`),
    KEY `FK_SENSOR_REF_TYPE_idx`        (`SENSOR_TYPE_ID`),
    KEY `FK_SENSOR_REF_AREA_idx`        (`SENSOR_AREA_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Physical sensor probe registry — links device, measurement type, and pond position';

-- -----------------------------------------------------------------------------
-- TABLE 16 — SENSOR_REALTIME_T
-- PURPOSE : Live sensor readings — last 3 months only (HOT table).
--           VALUE stored as DECIMAL for numeric range queries.
--           After 3 months → moved to SENSOR_ARCHIVE_T by nightly job.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_REALTIME_T` (
    `READING_ID`     INT           NOT NULL AUTO_INCREMENT,
    `SENSOR_ID`      INT           NOT NULL
                     COMMENT 'FK to SENSOR_REF_T',
    `VALUE`          DECIMAL(10,4) DEFAULT NULL
                     COMMENT 'Numeric reading — DECIMAL enables WHERE VALUE < 5.0 range queries',
    `RAW_VALUE`      VARCHAR(45)   DEFAULT NULL
                     COMMENT 'Original string from device — fallback if decimal conversion fails',
    `RECORDED_AT`    DATETIME      NOT NULL
                     COMMENT 'Exact timestamp of the reading from the sensor',
    PRIMARY KEY (`READING_ID`),
    KEY `FK_REALTIME_SENSOR_idx` (`SENSOR_ID`),
    KEY `IDX_REALTIME_RECORDED`  (`RECORDED_AT`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Live sensor readings (0-3 months). High-frequency hot table. Aged to SENSOR_ARCHIVE_T after 90 days.';

-- -----------------------------------------------------------------------------
-- TABLE 17 — SENSOR_ARCHIVE_T
-- PURPOSE : Cold storage for readings older than 3 months.
--           Identical structure to SENSOR_REALTIME_T.
--           Nightly job moves records: WHERE RECORDED_AT < NOW() - 90 DAYS.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_ARCHIVE_T` (
    `READING_ID`     INT           NOT NULL,
    `SENSOR_ID`      INT           NOT NULL
                     COMMENT 'FK to SENSOR_REF_T',
    `VALUE`          DECIMAL(10,4) DEFAULT NULL,
    `RAW_VALUE`      VARCHAR(45)   DEFAULT NULL,
    `RECORDED_AT`    DATETIME      NOT NULL
                     COMMENT 'Original timestamp preserved from SENSOR_REALTIME_T',
    PRIMARY KEY (`READING_ID`),
    KEY `IDX_ARCHIVE_SENSOR`   (`SENSOR_ID`),
    KEY `IDX_ARCHIVE_RECORDED` (`RECORDED_AT`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Cold archive for readings older than 90 days. Moved here by nightly scheduled job.';

-- -----------------------------------------------------------------------------
-- TABLE 18 — SENSOR_ALERT_T
-- PURPOSE : Alert threshold definitions per sensor.
--           When a reading breaches MIN or MAX, an SENSOR_INCIDENT_T row is created.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_ALERT_T` (
    `ALERT_ID`       INT           NOT NULL AUTO_INCREMENT,
    `SENSOR_ID`      INT           NOT NULL
                     COMMENT 'FK to SENSOR_REF_T — which sensor this threshold applies to',
    `ALERT_NAME`     VARCHAR(100)  NOT NULL
                     COMMENT 'e.g. Low DO Alert / High Temperature Warning',
    `MIN_VALUE`      DECIMAL(10,4) DEFAULT NULL
                     COMMENT 'Alert fires when reading goes BELOW this value',
    `MAX_VALUE`      DECIMAL(10,4) DEFAULT NULL
                     COMMENT 'Alert fires when reading goes ABOVE this value',
    `SEVERITY`       ENUM('LOW','MEDIUM','HIGH','CRITICAL') NOT NULL DEFAULT 'MEDIUM'
                     COMMENT 'LOW=dashboard only / MEDIUM=email / HIGH=SMS+email / CRITICAL=immediate all channels',
    `ENABLED`        TINYINT       NOT NULL DEFAULT 1,
    `CREATED_ON`     DATETIME      DEFAULT NULL,
    `CREATED_BY`     INT           DEFAULT NULL,
    `UPDATED_ON`     DATETIME      DEFAULT NULL,
    `UPDATED_BY`     INT           DEFAULT NULL,
    PRIMARY KEY (`ALERT_ID`),
    KEY `FK_ALERT_SENSOR_idx` (`SENSOR_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Sensor alert threshold definitions — breach triggers SENSOR_INCIDENT_T record';

-- -----------------------------------------------------------------------------
-- TABLE 19 — SENSOR_INCIDENT_T
-- PURPOSE : Records every threshold breach event.
--           ACKNOWLEDGED = 0 by default — stays on dashboard until operator acts.
-- -----------------------------------------------------------------------------
CREATE TABLE `SENSOR_INCIDENT_T` (
    `INCIDENT_ID`       INT           NOT NULL AUTO_INCREMENT,
    `ALERT_ID`          INT           NOT NULL
                        COMMENT 'FK to SENSOR_ALERT_T — which alert rule was breached',
    `SENSOR_ID`         INT           NOT NULL
                        COMMENT 'FK to SENSOR_REF_T — which sensor produced the breach value',
    `BREACH_VALUE`      DECIMAL(10,4) NOT NULL
                        COMMENT 'The actual reading that triggered this alert',
	`NOTES`             TEXT          NULL, 
    `ACKNOWLEDGED`      TINYINT       NOT NULL DEFAULT 0
                        COMMENT '0 = visible on dashboard / 1 = operator has acknowledged',
    `ACK_BY`            INT           DEFAULT NULL
                        COMMENT 'FK to LOGIN_T — who acknowledged this alert',
    `ACK_ON`            DATETIME      DEFAULT NULL
                        COMMENT 'Timestamp of acknowledgement',
    `CREATED_ON`        DATETIME      DEFAULT NULL
                        COMMENT 'Timestamp when breach was detected',
    PRIMARY KEY (`INCIDENT_ID`),
    KEY `FK_INCIDENT_ALERT_idx`  (`ALERT_ID`),
    KEY `FK_INCIDENT_SENSOR_idx` (`SENSOR_ID`),
    KEY `IDX_INCIDENT_ACK`       (`ACKNOWLEDGED`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Every sensor threshold breach — stays visible until operator acknowledges';

-- =============================================================================
-- DOMAIN 6 — MEDICAL RECORDS
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 20 — MEDICAL_RECORD_T
-- PURPOSE : Health and veterinary events per pond.
--           Regulatory compliance — most critical for food safety.
--           WITHDRAWAL_PERIOD_END blocks harvest before this date.
-- -----------------------------------------------------------------------------
CREATE TABLE `MEDICAL_RECORD_T` (
    `MED_ID`                 INT          NOT NULL AUTO_INCREMENT,
    `POND_ID`                INT          NOT NULL
                             COMMENT 'FK to POND_T — treatment is at pond level',
    `RECORD_DATE`            DATE         NOT NULL
                             COMMENT 'Date when the health event was first observed',
    `CONDITION_OBSERVED`     VARCHAR(255) NOT NULL
                             COMMENT 'What the farm worker SAW — symptoms in plain language',
    `DIAGNOSIS`              VARCHAR(255) DEFAULT NULL
                             COMMENT 'Veterinarian professional conclusion — different from observed symptoms',
    `TREATMENT_GIVEN`        VARCHAR(255) DEFAULT NULL,
    `DRUG_NAME`              VARCHAR(100) DEFAULT NULL,
    `DOSAGE`                 VARCHAR(100) DEFAULT NULL,
    `TREATED_BY`             VARCHAR(100) DEFAULT NULL
                             COMMENT 'Vet name and credentials',
    `WITHDRAWAL_PERIOD_END`  DATE         DEFAULT NULL
                             COMMENT 'Earliest safe harvest date after drug treatment — food safety critical',
    `MORTALITY_COUNT`        INT          NOT NULL DEFAULT 0
                             COMMENT 'Fish deaths attributable specifically to this health event',
    `RESOLVED`               TINYINT      NOT NULL DEFAULT 0
                             COMMENT '0 = ongoing / 1 = resolved',
    `RESOLUTION_DATE`        DATE         DEFAULT NULL,
    `NOTES`                  TEXT         DEFAULT NULL,
    `ENABLED`                TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`             DATETIME     DEFAULT NULL,
    `CREATED_BY`             INT          DEFAULT NULL,
    `UPDATED_ON`             DATETIME     DEFAULT NULL,
    `UPDATED_BY`             INT          DEFAULT NULL,
    PRIMARY KEY (`MED_ID`),
    KEY `FK_MED_POND_idx` (`POND_ID`),
    KEY `IDX_MED_DATE`    (`RECORD_DATE`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Veterinary and health event records per pond — regulatory compliance table';

-- =============================================================================
-- DOMAIN 7 — VISITOR LOG & FEEDBACK
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 21 — VISITOR_LOG_T
-- PURPOSE : Simple visitor register for the farm.
--           Captures who visited, when, why, and entry/exit times.
--           No complex metrics — kept simple as requested.
-- -----------------------------------------------------------------------------
CREATE TABLE `VISITOR_LOG_T` (
    `VISIT_ID`          INT          NOT NULL AUTO_INCREMENT,
    `FARM_ID`           INT          NOT NULL
                        COMMENT 'FK to FARM_T — which farm was visited',
    `VISITOR_NAME`      VARCHAR(100) NOT NULL
                        COMMENT 'Full name of the visitor',
    `VISITOR_COMPANY`   VARCHAR(100) DEFAULT NULL
                        COMMENT 'Organisation the visitor represents (if any)',
    `CONTACT_NUMBER`    VARCHAR(20)  DEFAULT NULL,
    `PURPOSE`           VARCHAR(50)  DEFAULT NULL
                        COMMENT 'COMMERCIAL / REGULATORY / EDUCATION / INSPECTION / PERSONAL',
    `VISIT_DATE`        DATE         NOT NULL,
    `TIME_IN`           TIME         DEFAULT NULL
                        COMMENT 'Arrival time at farm gate',
    `TIME_OUT`          TIME         DEFAULT NULL
                        COMMENT 'Departure time from farm gate',
    `HOST_STAFF_ID`     INT          DEFAULT NULL
                        COMMENT 'FK to STAFF_T — staff member who received this visitor',
    `NOTES`             TEXT         DEFAULT NULL
                        COMMENT 'Any notes about this visit',
    `CREATED_ON`        DATETIME     DEFAULT NULL,
    `CREATED_BY`        INT          DEFAULT NULL,
    `UPDATED_ON`        DATETIME     DEFAULT NULL,
    `UPDATED_BY`        INT          DEFAULT NULL,
    PRIMARY KEY (`VISIT_ID`),
    KEY `FK_VISIT_FARM_idx`  (`FARM_ID`),
    KEY `FK_VISIT_STAFF_idx` (`HOST_STAFF_ID`),
    KEY `IDX_VISIT_DATE`     (`VISIT_DATE`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Simple visitor register — entry time, exit time, purpose, and host staff';

-- -----------------------------------------------------------------------------
-- TABLE 22 — FEEDBACK_T
-- PURPOSE : Simple feedback collection.
--           NO rating / NO star system / NO categories.
--           Just entry/exit reference and a free-text written note.
--           Linked optionally to a VISITOR_LOG_T entry.
-- -----------------------------------------------------------------------------
CREATE TABLE `FEEDBACK_T` (
    `FEEDBACK_ID`       INT          NOT NULL AUTO_INCREMENT,
    `FARM_ID`           INT          NOT NULL
                        COMMENT 'FK to FARM_T — which farm this feedback is about',
    `VISIT_ID`          INT          DEFAULT NULL
                        COMMENT 'FK to VISITOR_LOG_T — links feedback to a specific visit if applicable',
    `SUBMITTED_BY`      VARCHAR(100) DEFAULT NULL
                        COMMENT 'Name of person giving feedback',
    `FEEDBACK_DATE`     DATE         NOT NULL
                        COMMENT 'Date feedback was given',
    `FEEDBACK_NOTE`     TEXT         NOT NULL
                        COMMENT 'Free-form written feedback — visitor writes whatever they want. No structure imposed.',
    `CREATED_ON`        DATETIME     DEFAULT NULL,
    `CREATED_BY`        INT          DEFAULT NULL,
    `UPDATED_ON`        DATETIME     DEFAULT NULL,
    `UPDATED_BY`        INT          DEFAULT NULL,
    PRIMARY KEY (`FEEDBACK_ID`),
    KEY `FK_FEEDBACK_FARM_idx`  (`FARM_ID`),
    KEY `FK_FEEDBACK_VISIT_idx` (`VISIT_ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Simple feedback table — free-text written note only. No ratings, no categories.';

-- =============================================================================
-- DOMAIN 8 — AUDIT & LOGGING
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 23 — AUDIT_LOG_T
-- PURPOSE : Complete data-change history for every table.
--           Written INSIDE stored procedure transactions.
--           Rolls back if transaction fails — data and audit always in sync.
--           TABLE_NAME is text (polymorphic) — one table audits everything.
-- -----------------------------------------------------------------------------
CREATE TABLE `AUDIT_LOG_T` (
    `AUDIT_ID`      INT          NOT NULL AUTO_INCREMENT,
    `TABLE_NAME`    VARCHAR(64)  NOT NULL
                    COMMENT 'Which table was changed — stored as text, not FK (polymorphic reference)',
    `RECORD_ID`     INT          DEFAULT NULL
                    COMMENT 'Primary key of the record that was changed',
    `ACTION`        ENUM('INSERT','UPDATE','DELETE') NOT NULL
                    COMMENT 'What type of change was made',
    `OLD_VALUES`    TEXT         DEFAULT NULL
                    COMMENT 'JSON snapshot of record BEFORE the change',
    `NEW_VALUES`    TEXT         DEFAULT NULL
                    COMMENT 'JSON snapshot of record AFTER the change',
    `CHANGED_BY`    INT          NOT NULL
                    COMMENT 'FK to LOGIN_T — who made this change',
    `SESSION_ID`    VARCHAR(64)  DEFAULT NULL
                    COMMENT 'Session identifier — which login session made this change',
    `CREATED_ON`    DATETIME     DEFAULT NULL,
    PRIMARY KEY (`AUDIT_ID`),
    KEY `IDX_AUDIT_TABLE`    (`TABLE_NAME`),
    KEY `IDX_AUDIT_RECORD`   (`TABLE_NAME`, `RECORD_ID`),
    KEY `IDX_AUDIT_DATE`     (`CREATED_ON`),
    KEY `IDX_AUDIT_USER`     (`CHANGED_BY`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Full data-change audit trail — written inside transactions, rolls back on failure';

-- -----------------------------------------------------------------------------
-- TABLE 24 — LOGIN_LOG_T
-- PURPOSE : Security audit — records every login, logout, and timeout event.
--           REMOTE_ADDR enables suspicious login detection.
--           ACTION distinguishes login events from logout events.
-- -----------------------------------------------------------------------------
CREATE TABLE `LOGIN_LOG_T` (
    `LOG_ID`        INT          NOT NULL AUTO_INCREMENT,
    `LOGIN_ID`      INT          NOT NULL
                    COMMENT 'FK to LOGIN_T — which account triggered this event',
    `SESSION_ID`    VARCHAR(64)  DEFAULT NULL
                    COMMENT 'Session identifier for tracking full session lifecycle',
    `REMOTE_ADDR`   VARCHAR(45)  DEFAULT NULL
                    COMMENT 'IP address of the device that logged in — for suspicious login detection',
    `FWD_FOR`       VARCHAR(45)  DEFAULT NULL
                    COMMENT 'X-Forwarded-For header — detects proxy usage',
    `USER_AGENT`    VARCHAR(255) DEFAULT NULL
                    COMMENT 'Browser and device information',
    `DEVICE_TYPE`   VARCHAR(45)  DEFAULT NULL
                    COMMENT 'Mobile / Desktop / Tablet',
    `ACTION`        ENUM('LOGIN','LOGOUT','TIMEOUT','OTP_SENT','OTP_VERIFIED','OTP_FAILED')
                    NOT NULL DEFAULT 'LOGIN'
                    COMMENT 'Type of authentication event — OTP events tracked here',
    `NOTE`          VARCHAR(255) DEFAULT NULL
                    COMMENT 'Additional context e.g. account locked / OTP resent',
    `CREATED_ON`    DATETIME     DEFAULT NULL,
    PRIMARY KEY (`LOG_ID`),
    KEY `FK_LOGINLOG_LOGIN_idx` (`LOGIN_ID`),
    KEY `IDX_LOGINLOG_DATE`     (`CREATED_ON`),
    KEY `IDX_LOGINLOG_ACTION`   (`ACTION`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Security audit log — every login, logout, timeout, and OTP event recorded';

-- -----------------------------------------------------------------------------
-- TABLE 25 — SYSTEM_LOG_T
-- PURPOSE : Server-side performance and error log.
--           Developer-facing — farm managers never see this.
--           LOG_LEVEL enables filtering by severity.
-- -----------------------------------------------------------------------------
CREATE TABLE `SYSTEM_LOG_T` (
    `LOG_ID`        INT          NOT NULL AUTO_INCREMENT,
    `MODULE_NAME`   VARCHAR(255) NOT NULL
                    COMMENT 'Which server module or API endpoint generated this log entry',
    `LOG_LEVEL`     ENUM('INFO','WARN','ERROR','DEBUG') NOT NULL DEFAULT 'INFO'
                    COMMENT 'INFO=normal / WARN=needs attention / ERROR=failed / DEBUG=developer use',
    `LOG_DETAIL`    TEXT         NOT NULL
                    COMMENT 'Full log message — TEXT type to handle long stack traces',
    `TIME_TAKEN_MS` INT          DEFAULT NULL
                    COMMENT 'Execution time in milliseconds — identifies slow queries',
    `SESSION_ID`    VARCHAR(64)  DEFAULT NULL
                    COMMENT 'Which user session triggered this log entry',
    `CREATED_ON`    DATETIME     DEFAULT NULL,
    `CREATED_BY`    INT          DEFAULT NULL,
    PRIMARY KEY (`LOG_ID`),
    KEY `IDX_SYSLOG_LEVEL`  (`LOG_LEVEL`),
    KEY `IDX_SYSLOG_DATE`   (`CREATED_ON`),
    KEY `IDX_SYSLOG_MODULE` (`MODULE_NAME`(100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Server performance and error log — developer facing only';

-- =============================================================================
-- DOMAIN 9 — SETTINGS & CONFIGURATION
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 26 — APP_SETTING_T
-- PURPOSE : Application-wide configuration settings (key-value store).
--           Stores global parameters such as default timezone, OTP expiry
--           duration, alert thresholds, feature flags, and branding defaults.
--           Scoped to a USER_ID so each farmer/tenant can have their own
--           application-level preferences. SETTING_KEY + USER_ID is unique.
--           NULL USER_ID = system-wide default that applies to all users.
-- -----------------------------------------------------------------------------
CREATE TABLE `APP_SETTING_T` (
    `APP_SETTING_ID`    INT          NOT NULL AUTO_INCREMENT,
    `USER_ID`           INT          DEFAULT NULL
                        COMMENT 'FK to USER_T — NULL means system-wide default, otherwise tenant-specific override',
    `SETTING_KEY`       VARCHAR(100) NOT NULL
                        COMMENT 'Unique key name e.g. DEFAULT_TIMEZONE / OTP_EXPIRY_MINUTES / MAX_LOGIN_ATTEMPTS / THEME_MODE',
    `SETTING_VALUE`     TEXT         NOT NULL
                        COMMENT 'Value stored as text — app layer casts to INT/BOOL/JSON as needed',
    `DATA_TYPE`         ENUM('STRING','INTEGER','BOOLEAN','DECIMAL','JSON') NOT NULL DEFAULT 'STRING'
                        COMMENT 'Hint for application layer on how to parse SETTING_VALUE',
    `SETTING_GROUP`     VARCHAR(50)  DEFAULT NULL
                        COMMENT 'Logical grouping e.g. SECURITY / NOTIFICATION / DISPLAY / SENSOR / REPORT',
    `DESCRIPTION`       VARCHAR(255) DEFAULT NULL
                        COMMENT 'Human-readable explanation of what this setting controls',
    `IS_SYSTEM`         TINYINT      NOT NULL DEFAULT 0
                        COMMENT '1 = core system setting — cannot be deleted by regular users',
    `ENABLED`           TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`        DATETIME     DEFAULT NULL,
    `CREATED_BY`        INT          DEFAULT NULL,
    `UPDATED_ON`        DATETIME     DEFAULT NULL,
    `UPDATED_BY`        INT          DEFAULT NULL,
    PRIMARY KEY (`APP_SETTING_ID`),
    UNIQUE KEY `UQ_APP_SETTING_KEY_USER` (`SETTING_KEY`, `USER_ID`),
    KEY `FK_APP_SETTING_USER_idx` (`USER_ID`),
    KEY `IDX_APP_SETTING_GROUP`   (`SETTING_GROUP`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Application-wide configuration — key-value store with per-user tenant overrides';

-- -----------------------------------------------------------------------------
-- TABLE 27 — DEVICE_SETTING_T
-- PURPOSE : Per-device configuration settings for IoT gateways.
--           Stores device-specific parameters such as data push interval,
--           sensor sampling frequency, alert escalation mode, WiFi SSID,
--           sleep schedule, and OTA update preferences.
--           SETTING_KEY + DEVICE_ID is unique — each device can have its
--           own value for every setting key.
-- -----------------------------------------------------------------------------
CREATE TABLE `DEVICE_SETTING_T` (
    `DEVICE_SETTING_ID`  INT          NOT NULL AUTO_INCREMENT,
    `DEVICE_ID`          INT          NOT NULL
                         COMMENT 'FK to DEVICE_T — which physical IoT gateway this setting belongs to',
    `SETTING_KEY`        VARCHAR(100) NOT NULL
                         COMMENT 'Unique key name e.g. DATA_PUSH_INTERVAL_SEC / SAMPLING_RATE_SEC / ALERT_MODE / WIFI_SSID',
    `SETTING_VALUE`      TEXT         NOT NULL
                         COMMENT 'Value stored as text — firmware or app layer casts as needed',
    `DATA_TYPE`          ENUM('STRING','INTEGER','BOOLEAN','DECIMAL','JSON') NOT NULL DEFAULT 'STRING'
                         COMMENT 'Hint for firmware/app on how to parse SETTING_VALUE',
    `SETTING_GROUP`      VARCHAR(50)  DEFAULT NULL
                         COMMENT 'Logical grouping e.g. CONNECTIVITY / SAMPLING / POWER / OTA / ALERT',
    `DESCRIPTION`        VARCHAR(255) DEFAULT NULL
                         COMMENT 'Human-readable explanation of what this setting controls on the device',
    `IS_SYNCED`          TINYINT      NOT NULL DEFAULT 0
                         COMMENT '0 = pending push to device / 1 = confirmed synced with physical device',
    `LAST_SYNCED_ON`     DATETIME     DEFAULT NULL
                         COMMENT 'Timestamp when device last acknowledged this setting',
    `ENABLED`            TINYINT      NOT NULL DEFAULT 1,
    `CREATED_ON`         DATETIME     DEFAULT NULL,
    `CREATED_BY`         INT          DEFAULT NULL,
    `UPDATED_ON`         DATETIME     DEFAULT NULL,
    `UPDATED_BY`         INT          DEFAULT NULL,
    PRIMARY KEY (`DEVICE_SETTING_ID`),
    UNIQUE KEY `UQ_DEVICE_SETTING_KEY_DEVICE` (`SETTING_KEY`, `DEVICE_ID`),
    KEY `FK_DEVICE_SETTING_DEVICE_idx` (`DEVICE_ID`),
    KEY `IDX_DEVICE_SETTING_GROUP`     (`SETTING_GROUP`),
    KEY `IDX_DEVICE_SETTING_SYNCED`    (`IS_SYNCED`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Per-device IoT configuration — key-value store with sync tracking to physical hardware';

-- =============================================================================
-- DOMAIN 10 — BATCH MANAGEMENT
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE 28 — BATCH_T
-- PURPOSE : Master record for one aggregated batch of fingerlings.
--           Each row represents all fingerlings of a given species delivered
--           into a specific pond on one calendar day.
--           ONE-DAY AGGREGATION enforced by UNIQUE KEY on
--           (SPECIES_ID, POND_ID, BATCH_DATE).
--           The owner and their role (SUPPLIER / FARMER) are derived
--           through the existing chain:
--             POND_T → FARM_T → USER_T → LOGIN_T → LOGIN_ROLE_T
--           No separate SUPPLIER_ID / FARMER_ID columns needed.
-- -----------------------------------------------------------------------------
CREATE TABLE `BATCH_T` (
    `BATCH_ID`      INT      NOT NULL AUTO_INCREMENT
                    COMMENT 'Primary key',
    `SPECIES_ID`    INT      NOT NULL
                    COMMENT 'FK to FISH_SPECIES_T — type of fish in this batch',
    `POND_ID`       INT      NOT NULL
                    COMMENT 'FK to POND_T — the pond this batch belongs to. POND → FARM → USER → LOGIN → ROLE gives the owner and their role.',
    `BATCH_DATE`    DATE     NOT NULL
                    COMMENT 'Calendar date — drives one-day aggregation. All deliveries for same species + pond on this date merge into one batch.',
    `QUANTITY`      INT      NOT NULL DEFAULT 0
                    COMMENT 'Total fingerling count in this batch (accumulates across same-day deliveries)',
    `BATCH_STATUS`  ENUM('OPEN','CLOSED')
                    NOT NULL DEFAULT 'OPEN'
                    COMMENT 'OPEN = same-day additions still allowed / CLOSED = batch finalised',
    `NOTES`         TEXT     DEFAULT NULL
                    COMMENT 'Optional remarks about this batch',
    `ENABLED`       TINYINT  NOT NULL DEFAULT 1,
    `CREATED_ON`    DATETIME DEFAULT NULL,
    `CREATED_BY`    INT      DEFAULT NULL
                    COMMENT 'FK to LOGIN_T — who recorded this batch',
    `UPDATED_ON`    DATETIME DEFAULT NULL,
    `UPDATED_BY`    INT      DEFAULT NULL,
    PRIMARY KEY (`BATCH_ID`),
    UNIQUE KEY `UQ_BATCH_ONE_DAY` (
        `SPECIES_ID`,
        `POND_ID`,
        `BATCH_DATE`
    ),
    KEY `FK_BATCH_SPECIES_idx` (`SPECIES_ID`),
    KEY `FK_BATCH_POND_idx`    (`POND_ID`),
    KEY `IDX_BATCH_DATE`       (`BATCH_DATE`),
    KEY `IDX_BATCH_STATUS`     (`BATCH_STATUS`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='One-day aggregated fingerling batch per species per pond. Owner/role derived from POND → FARM → USER → LOGIN → ROLE chain.';

-- =============================================================================
-- FOREIGN KEY CONSTRAINTS
-- All use ON DELETE NO ACTION ON UPDATE NO ACTION
-- This forces soft deletes via ENABLED flag — no orphaned records ever
-- =============================================================================

-- DOMAIN 1 — USER & ACCESS
ALTER TABLE `LOGIN_T`
    ADD CONSTRAINT `FK_LOGIN_ROLE`
        FOREIGN KEY (`ROLE_ID`) REFERENCES `LOGIN_ROLE_T` (`ROLE_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `USER_T`
    ADD CONSTRAINT `FK_USER_LOGIN`
        FOREIGN KEY (`LOGIN_ID`) REFERENCES `LOGIN_T` (`LOGIN_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 2 — FARM & POND
ALTER TABLE `FARM_T`
    ADD CONSTRAINT `FK_FARM_USER`
        FOREIGN KEY (`USER_ID`) REFERENCES `USER_T` (`USER_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `POND_T`
    ADD CONSTRAINT `FK_POND_FARM`
        FOREIGN KEY (`FARM_ID`) REFERENCES `FARM_T` (`FARM_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `POND_LEASE_T`
    ADD CONSTRAINT `FK_LEASE_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `POND_PUBLIC_PERMIT_T`
    ADD CONSTRAINT `FK_PERMIT_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 3 — FISH
ALTER TABLE `FISH_T`
    ADD CONSTRAINT `FK_FISH_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_FISH_SPECIES`
        FOREIGN KEY (`SPECIES_ID`) REFERENCES `FISH_SPECIES_T` (`SPECIES_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_FISH_SUPPLIER`
        FOREIGN KEY (`SUPPLIER_ID`) REFERENCES `USER_T` (`USER_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `FISH_REPORT_T`
    ADD CONSTRAINT `FK_REPORT_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 4 — STAFF & TASKS
ALTER TABLE `STAFF_T`
    ADD CONSTRAINT `FK_STAFF_FARM`
        FOREIGN KEY (`FARM_ID`) REFERENCES `FARM_T` (`FARM_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_STAFF_LOGIN`
        FOREIGN KEY (`LOGIN_ID`) REFERENCES `LOGIN_T` (`LOGIN_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_STAFF_SUPERVISOR`
        FOREIGN KEY (`SUPERVISOR_ID`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `HOUSEKEEPING_T`
    ADD CONSTRAINT `FK_HK_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_FARM`
        FOREIGN KEY (`FARM_ID`) REFERENCES `FARM_T` (`FARM_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_JOB`
        FOREIGN KEY (`JOB_ID`) REFERENCES `JOB_T` (`JOB_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_ASSIGNED_TO`
        FOREIGN KEY (`ASSIGNED_TO`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_ASSIGNED_BY`
        FOREIGN KEY (`ASSIGNED_BY`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_COMPLETED_BY`
        FOREIGN KEY (`COMPLETED_BY`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_HK_VERIFIED_BY`
        FOREIGN KEY (`VERIFIED_BY`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 5 — IoT
ALTER TABLE `DEVICE_T`
    ADD CONSTRAINT `FK_DEVICE_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_DEVICE_USER`
        FOREIGN KEY (`USER_ID`) REFERENCES `USER_T` (`USER_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `SENSOR_REF_T`
    ADD CONSTRAINT `FK_SENSOR_REF_DEVICE`
        FOREIGN KEY (`DEVICE_ID`) REFERENCES `DEVICE_T` (`DEVICE_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_SENSOR_REF_TYPE`
        FOREIGN KEY (`SENSOR_TYPE_ID`) REFERENCES `SENSOR_TYPE_T` (`SENSOR_TYPE_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_SENSOR_REF_AREA`
        FOREIGN KEY (`SENSOR_AREA_ID`) REFERENCES `SENSOR_AREA_T` (`AREA_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `SENSOR_REALTIME_T`
    ADD CONSTRAINT `FK_REALTIME_SENSOR`
        FOREIGN KEY (`SENSOR_ID`) REFERENCES `SENSOR_REF_T` (`SENSOR_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `SENSOR_ALERT_T`
    ADD CONSTRAINT `FK_ALERT_SENSOR`
        FOREIGN KEY (`SENSOR_ID`) REFERENCES `SENSOR_REF_T` (`SENSOR_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `SENSOR_INCIDENT_T`
    ADD CONSTRAINT `FK_INCIDENT_ALERT`
        FOREIGN KEY (`ALERT_ID`) REFERENCES `SENSOR_ALERT_T` (`ALERT_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_INCIDENT_SENSOR`
        FOREIGN KEY (`SENSOR_ID`) REFERENCES `SENSOR_REF_T` (`SENSOR_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 6 — MEDICAL
ALTER TABLE `MEDICAL_RECORD_T`
    ADD CONSTRAINT `FK_MED_POND`
        FOREIGN KEY (`POND_ID`) REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 7 — VISITOR & FEEDBACK
ALTER TABLE `VISITOR_LOG_T`
    ADD CONSTRAINT `FK_VISIT_FARM`
        FOREIGN KEY (`FARM_ID`) REFERENCES `FARM_T` (`FARM_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_VISIT_STAFF`
        FOREIGN KEY (`HOST_STAFF_ID`) REFERENCES `STAFF_T` (`STAFF_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `FEEDBACK_T`
    ADD CONSTRAINT `FK_FEEDBACK_FARM`
        FOREIGN KEY (`FARM_ID`) REFERENCES `FARM_T` (`FARM_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_FEEDBACK_VISIT`
        FOREIGN KEY (`VISIT_ID`) REFERENCES `VISITOR_LOG_T` (`VISIT_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 8 — AUDIT
ALTER TABLE `LOGIN_LOG_T`
    ADD CONSTRAINT `FK_LOGINLOG_LOGIN`
        FOREIGN KEY (`LOGIN_ID`) REFERENCES `LOGIN_T` (`LOGIN_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 9 — SETTINGS
ALTER TABLE `APP_SETTING_T`
    ADD CONSTRAINT `FK_APP_SETTING_USER`
        FOREIGN KEY (`USER_ID`) REFERENCES `USER_T` (`USER_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

ALTER TABLE `DEVICE_SETTING_T`
    ADD CONSTRAINT `FK_DEVICE_SETTING_DEVICE`
        FOREIGN KEY (`DEVICE_ID`) REFERENCES `DEVICE_T` (`DEVICE_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- DOMAIN 10 — BATCH
ALTER TABLE `BATCH_T`
    ADD CONSTRAINT `FK_BATCH_SPECIES`
        FOREIGN KEY (`SPECIES_ID`) REFERENCES `FISH_SPECIES_T` (`SPECIES_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION,
    ADD CONSTRAINT `FK_BATCH_POND`
        FOREIGN KEY (`POND_ID`)    REFERENCES `POND_T` (`POND_ID`)
        ON DELETE NO ACTION ON UPDATE NO ACTION;

-- =============================================================================
-- SEED DATA — Minimum reference data required for system operation
-- Uses INSERT IGNORE to safely skip rows that already exist on re-runs.
-- =============================================================================

-- Roles
INSERT INTO `LOGIN_ROLE_T` (`ROLE_NAME`, `DESCRIPTION`, `ENABLED`, `CREATED_ON`) VALUES
('SUPER_ADMIN',  'Full system access — all farms all data',           1, NOW()),
('FARMER',       'Farm owner — individual, company, or joint group',  1, NOW()),
('SUPPLIER',     'Supply chain user — fish stock or feed supplier',   1, NOW()),
('SUPERVISOR',   'Manages staff and approves task completions',       1, NOW()),
('STAFF',        'Operational worker — data entry and field tasks',   1, NOW()),
('VIEWER',       'Read-only access — reports and dashboards only',    1, NOW());

-- Sensor types
INSERT INTO `SENSOR_TYPE_T` (`SENSOR_TYPE_NAME`, `UNIT`, `DESCRIPTION`, `ENABLED`, `CREATED_ON`) VALUES
('Temperature',       '°C',   'Water temperature — critical for fish metabolism and growth',  1, NOW()),
('Dissolved Oxygen',  'mg/L', 'Oxygen dissolved in water — critical fish survival parameter', 1, NOW()),
('pH',                'pH',   'Water acidity/alkalinity — affects fish health and feed uptake',1, NOW()),
('Salinity',          'PSU',  'Salt concentration — important for brackish/marine species',    1, NOW()),
('Turbidity',         'NTU',  'Water clarity — high turbidity indicates poor water quality',   1, NOW()),
('Ammonia',           'ppm',  'Ammonia level — toxic to fish at elevated concentrations',      1, NOW()),
('Water Level',       'cm',   'Pond water level — monitors evaporation and leakage',           1, NOW()),
('Feed Consumption',  'kg',   'Feed dispensed — used for FCR (Feed Conversion Ratio) tracking',1, NOW());

-- Sensor areas
INSERT INTO `SENSOR_AREA_T` (`AREA_NAME`, `VERTICAL_POSITION`, `HORIZONTAL_POSITION`, `ENABLED`, `CREATED_ON`) VALUES
('Upper Surface',     'SURFACE', 'CENTRE',  1, NOW()),
('Mid Water Column',  'MID',     'CENTRE',  1, NOW()),
('Bottom Layer',      'BOTTOM',  'CENTRE',  1, NOW()),
('Inlet Point',       'SURFACE', 'INLET',   1, NOW()),
('Outlet Point',      'SURFACE', 'OUTLET',  1, NOW()),
('North Corner',      'SURFACE', 'NORTH',   1, NOW()),
('South Corner',      'SURFACE', 'SOUTH',   1, NOW()),
('Centre Pond',       'MID',     'CENTRE',  1, NOW()),
('Custom Position',   'CUSTOM',  'CUSTOM',  1, NOW());

-- Fish species
INSERT INTO `FISH_SPECIES_T`
    (`COMMON_NAME`, `SCIENTIFIC_NAME`, `AVG_TIME_TO_HALF_KG`, `AVG_TIME_TO_ONE_KG`,
     `AVG_DAYS_TO_MARKET`, `OPTIMAL_TEMP_MIN`, `OPTIMAL_TEMP_MAX`,
     `OPTIMAL_PH_MIN`, `OPTIMAL_PH_MAX`, `OPTIMAL_DO_MIN`, `ENABLED`, `CREATED_ON`)
VALUES
('Nile Tilapia',    'Oreochromis niloticus',  120, 240, 300, 25.00, 30.00, 6.5, 8.5, 5.0, 1, NOW()),
('Atlantic Salmon', 'Salmo salar',            180, 365, 540,  8.00, 14.00, 6.5, 8.5, 7.0, 1, NOW()),
('Rainbow Trout',   'Oncorhynchus mykiss',    150, 300, 420, 10.00, 18.00, 6.5, 8.0, 7.0, 1, NOW()),
('Catfish',         'Clarias gariepinus',     110, 220, 300, 24.00, 30.00, 6.5, 8.5, 4.0, 1, NOW()),
('Carp',            'Cyprinus carpio',        130, 260, 360, 20.00, 28.00, 7.0, 8.5, 5.0, 1, NOW()),
('Sea Bass',        'Dicentrarchus labrax',   200, 400, 550, 18.00, 25.00, 7.5, 8.5, 6.0, 1, NOW());

-- Job catalogue
INSERT INTO `JOB_T` (`JOB_NAME`, `JOB_CATEGORY`, `ESTIMATED_HOURS`, `FREQUENCY`, `REQUIRES_CHEMICALS`, `REQUIRES_VERIFICATION`, `ENABLED`, `CREATED_ON`) VALUES
('Daily Fish Feeding',          'FEEDING',     1.0,  'DAILY',      0, 1, 1, NOW()),
('Fish Count and Record',       'COUNTING',    2.0,  'WEEKLY',     0, 1, 1, NOW()),
('Pond Water Testing',          'MAINTENANCE', 0.5,  'DAILY',      0, 1, 1, NOW()),
('Net Cleaning and Repair',     'MAINTENANCE', 3.0,  'WEEKLY',     0, 1, 1, NOW()),
('Tank and Pond Wall Cleaning', 'CLEANING',    4.0,  'MONTHLY',    1, 1, 1, NOW()),
('Equipment Inspection Check',  'MAINTENANCE', 1.5,  'WEEKLY',     0, 1, 1, NOW()),
('Water Treatment Application', 'MAINTENANCE', 1.0,  'AS_NEEDED',  1, 1, 1, NOW()),
('Medication Round',            'MEDICAL',     1.0,  'AS_NEEDED',  1, 1, 1, NOW()),
('Feed Store Inventory Check',  'MAINTENANCE', 0.5,  'WEEKLY',     0, 0, 1, NOW()),
('Pond Security Inspection',    'SECURITY',    1.0,  'DAILY',      0, 0, 1, NOW());

-- Default application settings (system-wide — USER_ID = NULL)
INSERT INTO `APP_SETTING_T`
    (`USER_ID`, `SETTING_KEY`, `SETTING_VALUE`, `DATA_TYPE`, `SETTING_GROUP`, `DESCRIPTION`, `IS_SYSTEM`, `ENABLED`, `CREATED_ON`)
VALUES
(NULL, 'DEFAULT_TIMEZONE',         '+05:30',    'STRING',  'DISPLAY',       'Default timezone offset for date/time display',                   1, 1, NOW()),
(NULL, 'OTP_EXPIRY_MINUTES',       '5',         'INTEGER', 'SECURITY',      'Minutes before OTP expires — default 5 minutes',                  1, 1, NOW()),
(NULL, 'MAX_LOGIN_ATTEMPTS',       '5',         'INTEGER', 'SECURITY',      'Max consecutive failed logins before account lockout',            1, 1, NOW()),
(NULL, 'MAX_OTP_ATTEMPTS',         '3',         'INTEGER', 'SECURITY',      'Max wrong OTP entries before OTP invalidation',                   1, 1, NOW()),
(NULL, 'SESSION_TIMEOUT_MINUTES',  '30',        'INTEGER', 'SECURITY',      'Minutes of inactivity before auto-logout',                        1, 1, NOW()),
(NULL, 'PASSWORD_MIN_LENGTH',      '8',         'INTEGER', 'SECURITY',      'Minimum characters for user passwords',                           1, 1, NOW()),
(NULL, 'SENSOR_ARCHIVE_DAYS',      '90',        'INTEGER', 'SENSOR',        'Days after which sensor data moves from realtime to archive',     1, 1, NOW()),
(NULL, 'REPORT_AUTO_GENERATE',     'true',      'BOOLEAN', 'REPORT',        'Enable/disable automatic weekly report generation',               1, 1, NOW()),
(NULL, 'ALERT_EMAIL_ENABLED',      'true',      'BOOLEAN', 'NOTIFICATION',  'Enable/disable email notifications for sensor alerts',            1, 1, NOW()),
(NULL, 'ALERT_SMS_ENABLED',        'true',      'BOOLEAN', 'NOTIFICATION',  'Enable/disable SMS notifications for sensor alerts',              1, 1, NOW()),
(NULL, 'THEME_MODE',               'LIGHT',     'STRING',  'DISPLAY',       'Default UI theme — LIGHT or DARK',                                0, 1, NOW()),
(NULL, 'LANGUAGE',                 'en',        'STRING',  'DISPLAY',       'Default language code — en / hi / ta / te / bn',                  0, 1, NOW()),
(NULL, 'CURRENCY',                 'INR',       'STRING',  'DISPLAY',       'Default currency code for financial displays',                    0, 1, NOW()),
(NULL, 'DATE_FORMAT',              'DD-MM-YYYY','STRING',  'DISPLAY',       'Date display format across the application',                      0, 1, NOW()),
(NULL, 'FISH_BATCH_WINDOW_HOURS',  '4',         'INTEGER', 'FISH',          'Hours within which fish entries are grouped as one batch',         1, 1, NOW());

-- =============================================================================
-- STORED PROCEDURES — TRANSACTIONAL BUSINESS LOGIC
-- =============================================================================
-- DESIGN PRINCIPLES:
--   1. Every multi-step data change is wrapped in START TRANSACTION / COMMIT.
--   2. On ANY error, ROLLBACK undoes ALL changes atomically.
--   3. AUDIT_LOG_T is written INSIDE the transaction so it also rolls back
--      on failure — data and audit trail remain perfectly in sync.
--   4. All procedures adapted for V2 schema tables (FISH_T, POND_T, etc.)
-- =============================================================================

DELIMITER $$

-- ---------------------------------------------------------------------------
-- SP 1: sp_introduce_fish
-- PURPOSE: Atomically inserts a new fish record into FISH_T and increments
--          the CURRENT_FISH_COUNT on the target POND_T row.
--          If any step fails, the entire introduction is rolled back.
-- USAGE:   CALL sp_introduce_fish(1, 2, NULL, NULL, 'Mumbai Hatchery',
--                '2024-06-01', '2024-06-01 08:30:00',
--                'UNKNOWN', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_introduce_fish`(
    IN  p_pond_id               INT,
    IN  p_species_id            INT,
    IN  p_supplier_id           INT,
    IN  p_tag_id                VARCHAR(50),
    IN  p_place_of_introduction VARCHAR(255),
    IN  p_date_of_introduction  DATE,
    IN  p_entry_datetime        DATETIME,
    IN  p_gender                VARCHAR(10),
    IN  p_created_by            INT,
    OUT p_result_message        VARCHAR(255)
)
BEGIN
    DECLARE v_fish_id    INT DEFAULT 0;
    DECLARE v_error_msg  VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Insert new fish record
        INSERT INTO `FISH_T` (
            `POND_ID`, `SPECIES_ID`, `SUPPLIER_ID`, `TAG_ID`,
            `PLACE_OF_INTRODUCTION`, `DATE_OF_INTRODUCTION`, `ENTRY_DATETIME`,
            `GENDER`,
            `CURRENT_STATUS`, `ENABLED`, `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_species_id, p_supplier_id, p_tag_id,
            p_place_of_introduction, p_date_of_introduction, p_entry_datetime,
            p_gender,
            'ALIVE', 1, NOW(), p_created_by
        );
        SET v_fish_id = LAST_INSERT_ID();

        -- 2. Increment live fish count on the target pond
        UPDATE `POND_T`
        SET    `CURRENT_FISH_COUNT` = `CURRENT_FISH_COUNT` + 1,
               `UPDATED_ON`        = NOW(),
               `UPDATED_BY`        = p_created_by
        WHERE  `POND_ID`           = p_pond_id;

        -- 3. Write audit record (rolls back with the transaction if needed)
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'FISH_T', v_fish_id, 'INSERT',
            JSON_OBJECT(
                'POND_ID',    p_pond_id,
                'SPECIES_ID', p_species_id,
                'TAG_ID',     IFNULL(p_tag_id, 'NONE')
            ),
            p_created_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — FISH_ID: ', v_fish_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 2: sp_record_culling
-- PURPOSE: Updates FISH_T status to CULLED/SOLD/DECEASED, decrements
--          POND_T.CURRENT_FISH_COUNT, and writes a full audit trail.
--          All in one atomic transaction.
-- USAGE:   CALL sp_record_culling(42, '2024-08-15', 'Harvest',
--                850.50, 'CULLED', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_record_culling`(
    IN  p_fish_id          INT,
    IN  p_culling_date     DATE,
    IN  p_culling_reason   VARCHAR(100),
    IN  p_culling_weight_g DECIMAL(8,2),
    IN  p_new_status       VARCHAR(20),
    IN  p_performed_by     INT,
    OUT p_result_message   VARCHAR(255)
)
BEGIN
    DECLARE v_pond_id    INT DEFAULT 0;
    DECLARE v_old_status VARCHAR(20);
    DECLARE v_error_msg  VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Lock the fish row and capture current state for audit
        SELECT `POND_ID`, `CURRENT_STATUS`
        INTO   v_pond_id, v_old_status
        FROM   `FISH_T`
        WHERE  `FISH_ID` = p_fish_id FOR UPDATE;

        -- 2. Update fish status
        UPDATE `FISH_T`
        SET    `CURRENT_STATUS`   = p_new_status,
               `DATE_OF_CULLING`  = p_culling_date,
               `CULLING_REASON`   = p_culling_reason,
               `CULLING_WEIGHT_G` = p_culling_weight_g,
               `UPDATED_ON`       = NOW(),
               `UPDATED_BY`       = p_performed_by
        WHERE  `FISH_ID`          = p_fish_id;

        -- 3. Decrement pond fish count (never below zero)
        UPDATE `POND_T`
        SET    `CURRENT_FISH_COUNT` = GREATEST(`CURRENT_FISH_COUNT` - 1, 0),
               `UPDATED_ON`        = NOW(),
               `UPDATED_BY`        = p_performed_by
        WHERE  `POND_ID`           = v_pond_id;

        -- 4. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'FISH_T', p_fish_id, 'UPDATE',
            JSON_OBJECT('STATUS', v_old_status),
            JSON_OBJECT('STATUS', p_new_status, 'CULLING_DATE', p_culling_date,
                        'REASON', p_culling_reason, 'WEIGHT_G', p_culling_weight_g),
            p_performed_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — Fish ', p_fish_id, ' status → ', p_new_status);
END$$

-- ---------------------------------------------------------------------------
-- SP 3: sp_transfer_fish
-- PURPOSE: Atomically moves a fish from one pond to another.
--          Decrements source pond count, increments target pond count,
--          updates FISH_T.POND_ID, and writes audit for all changes.
-- USAGE:   CALL sp_transfer_fish(42, 3, 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_transfer_fish`(
    IN  p_fish_id          INT,
    IN  p_target_pond_id   INT,
    IN  p_performed_by     INT,
    OUT p_result_message   VARCHAR(255)
)
BEGIN
    DECLARE v_source_pond_id INT DEFAULT 0;
    DECLARE v_error_msg      VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Lock fish row and capture source pond
        SELECT `POND_ID`
        INTO   v_source_pond_id
        FROM   `FISH_T`
        WHERE  `FISH_ID` = p_fish_id FOR UPDATE;

        -- 2. Prevent no-op transfer to same pond
        IF v_source_pond_id = p_target_pond_id THEN
            SET p_result_message = 'ERROR — Source and target pond are the same';
            ROLLBACK;
        ELSE
            -- 3. Update fish to new pond
            UPDATE `FISH_T`
            SET    `POND_ID`          = p_target_pond_id,
                   `CURRENT_STATUS`   = 'TRANSFERRED',
                   `UPDATED_ON`       = NOW(),
                   `UPDATED_BY`       = p_performed_by
            WHERE  `FISH_ID`          = p_fish_id;

            -- 4. Decrement source pond count
            UPDATE `POND_T`
            SET    `CURRENT_FISH_COUNT` = GREATEST(`CURRENT_FISH_COUNT` - 1, 0),
                   `UPDATED_ON`        = NOW(),
                   `UPDATED_BY`        = p_performed_by
            WHERE  `POND_ID`           = v_source_pond_id;

            -- 5. Increment target pond count
            UPDATE `POND_T`
            SET    `CURRENT_FISH_COUNT` = `CURRENT_FISH_COUNT` + 1,
                   `UPDATED_ON`        = NOW(),
                   `UPDATED_BY`        = p_performed_by
            WHERE  `POND_ID`           = p_target_pond_id;

            -- 6. Audit trail
            INSERT INTO `AUDIT_LOG_T` (
                `TABLE_NAME`, `RECORD_ID`, `ACTION`,
                `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
            ) VALUES (
                'FISH_T', p_fish_id, 'UPDATE',
                JSON_OBJECT('POND_ID', v_source_pond_id),
                JSON_OBJECT('POND_ID', p_target_pond_id, 'STATUS', 'TRANSFERRED'),
                p_performed_by, NOW()
            );

            COMMIT;
            SET p_result_message = CONCAT('SUCCESS — Fish ', p_fish_id,
                ' moved from Pond ', v_source_pond_id, ' → Pond ', p_target_pond_id);
        END IF;
END$$

-- ---------------------------------------------------------------------------
-- SP 4: sp_record_medical_event
-- PURPOSE: Inserts a new medical record for a pond. If mortality occurred,
--          decrements POND_T.CURRENT_FISH_COUNT by the mortality count.
--          Full audit trail included.
-- USAGE:   CALL sp_record_medical_event(1, '2024-07-20', 'White spots on fins',
--                'Ichthyophthirius (Ich)', 'Salt bath 3%', 'NaCl', '3% for 30min',
--                'Dr. Sharma MVSc', '2024-08-03', 5, 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_record_medical_event`(
    IN  p_pond_id                INT,
    IN  p_record_date            DATE,
    IN  p_condition_observed     VARCHAR(255),
    IN  p_diagnosis              VARCHAR(255),
    IN  p_treatment_given        VARCHAR(255),
    IN  p_drug_name              VARCHAR(100),
    IN  p_dosage                 VARCHAR(100),
    IN  p_treated_by             VARCHAR(100),
    IN  p_withdrawal_period_end  DATE,
    IN  p_mortality_count        INT,
    IN  p_created_by             INT,
    OUT p_result_message         VARCHAR(255)
)
BEGIN
    DECLARE v_med_id     INT DEFAULT 0;
    DECLARE v_error_msg  VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Insert medical record
        INSERT INTO `MEDICAL_RECORD_T` (
            `POND_ID`, `RECORD_DATE`, `CONDITION_OBSERVED`, `DIAGNOSIS`,
            `TREATMENT_GIVEN`, `DRUG_NAME`, `DOSAGE`, `TREATED_BY`,
            `WITHDRAWAL_PERIOD_END`, `MORTALITY_COUNT`,
            `RESOLVED`, `ENABLED`, `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_record_date, p_condition_observed, p_diagnosis,
            p_treatment_given, p_drug_name, p_dosage, p_treated_by,
            p_withdrawal_period_end, IFNULL(p_mortality_count, 0),
            0, 1, NOW(), p_created_by
        );
        SET v_med_id = LAST_INSERT_ID();

        -- 2. If fish died, decrement the pond's live count
        IF p_mortality_count > 0 THEN
            UPDATE `POND_T`
            SET    `CURRENT_FISH_COUNT` = GREATEST(`CURRENT_FISH_COUNT` - p_mortality_count, 0),
                   `UPDATED_ON`        = NOW(),
                   `UPDATED_BY`        = p_created_by
            WHERE  `POND_ID`           = p_pond_id;
        END IF;

        -- 3. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'MEDICAL_RECORD_T', v_med_id, 'INSERT',
            JSON_OBJECT(
                'POND_ID',    p_pond_id,
                'CONDITION',  p_condition_observed,
                'DRUG',       IFNULL(p_drug_name, 'NONE'),
                'MORTALITY',  IFNULL(p_mortality_count, 0)
            ),
            p_created_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — MED_ID: ', v_med_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 5: sp_archive_sensor_data
-- PURPOSE: Moves sensor readings older than 90 days from the HOT table
--          (SENSOR_REALTIME_T) to the COLD table (SENSOR_ARCHIVE_T).
--          Both COPY and DELETE happen inside one transaction — if DELETE
--          fails, the COPY is rolled back too. No data duplication ever.
-- USAGE:   CALL sp_archive_sensor_data(@result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_archive_sensor_data`(
    OUT p_result_message VARCHAR(255)
)
BEGIN
    DECLARE v_rows_moved INT DEFAULT 0;
    DECLARE v_error_msg  VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- Step A: COPY data older than 90 days to the Archive table
        INSERT INTO `SENSOR_ARCHIVE_T` (`READING_ID`, `SENSOR_ID`, `VALUE`, `RAW_VALUE`, `RECORDED_AT`)
        SELECT `READING_ID`, `SENSOR_ID`, `VALUE`, `RAW_VALUE`, `RECORDED_AT`
        FROM `SENSOR_REALTIME_T`
        WHERE `RECORDED_AT` < NOW() - INTERVAL 90 DAY;

        SET v_rows_moved = ROW_COUNT();

        -- Step B: DELETE that copied data from the Realtime table
        DELETE FROM `SENSOR_REALTIME_T`
        WHERE `RECORDED_AT` < NOW() - INTERVAL 90 DAY;

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — Archived ', v_rows_moved, ' readings');
END$$

-- ---------------------------------------------------------------------------
-- SP 6: sp_generate_weekly_report
-- PURPOSE: Auto-populates a FISH_REPORT_T row for a given pond and week.
--          Calculates fish count, mortality, average weight/size from FISH_T
--          and MEDICAL_RECORD_T data. Writes audit trail.
-- USAGE:   CALL sp_generate_weekly_report(1, '2024-07-15', '2024-07-21', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_generate_weekly_report`(
    IN  p_pond_id           INT,
    IN  p_week_start        DATE,
    IN  p_week_end          DATE,
    IN  p_generated_by      INT,
    OUT p_result_message    VARCHAR(255)
)
BEGIN
    DECLARE v_report_id       INT DEFAULT 0;
    DECLARE v_fish_count_end  INT DEFAULT 0;
    DECLARE v_mortality       INT DEFAULT 0;
    DECLARE v_error_msg       VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Count currently alive fish in this pond
        SELECT COUNT(*)
        INTO   v_fish_count_end
        FROM   `FISH_T`
        WHERE  `POND_ID` = p_pond_id
          AND  `CURRENT_STATUS` = 'ALIVE'
          AND  `ENABLED` = 1;

        -- 2. Count mortality this week (fish that were culled/deceased this week)
        SELECT COUNT(*)
        INTO   v_mortality
        FROM   `FISH_T`
        WHERE  `POND_ID` = p_pond_id
          AND  `CURRENT_STATUS` IN ('CULLED', 'DECEASED')
          AND  `DATE_OF_CULLING` BETWEEN p_week_start AND p_week_end
          AND  `ENABLED` = 1;

        -- 3. Insert the report row
        INSERT INTO `FISH_REPORT_T` (
            `POND_ID`, `REPORT_WEEK_START`, `REPORT_WEEK_END`,
            `FISH_COUNT_END`, `MORTALITY_THIS_WEEK`,
            `GENERATED_ON`, `GENERATED_BY`,
            `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_week_start, p_week_end,
            v_fish_count_end, v_mortality,
            NOW(), p_generated_by,
            NOW(), p_generated_by
        );
        SET v_report_id = LAST_INSERT_ID();

        -- 4. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'FISH_REPORT_T', v_report_id, 'INSERT',
            JSON_OBJECT(
                'POND_ID',   p_pond_id,
                'WEEK',      CONCAT(p_week_start, ' to ', p_week_end),
                'FISH_COUNT', v_fish_count_end,
                'MORTALITY',  v_mortality
            ),
            p_generated_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — REPORT_ID: ', v_report_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 7: sp_assign_task
-- PURPOSE: Creates a new task assignment in HOUSEKEEPING_T with full audit.
--          Links task to a job from JOB_T catalogue, assigns to staff,
--          and records who assigned it.
-- USAGE:   CALL sp_assign_task(1, 2, 3, 'FEEDING', 'Morning feed round',
--                'North Bank', 7, 12, '2024-07-20', '2024-07-20', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_assign_task`(
    IN  p_pond_id        INT,
    IN  p_farm_id        INT,
    IN  p_job_id         INT,
    IN  p_task_type      VARCHAR(50),
    IN  p_task_detail    TEXT,
    IN  p_area           VARCHAR(100),
    IN  p_assigned_to    INT,
    IN  p_assigned_by    INT,
    IN  p_assigned_date  DATE,
    IN  p_due_date       DATE,
    IN  p_created_by     INT,
    OUT p_result_message VARCHAR(255)
)
BEGIN
    DECLARE v_hk_id      INT DEFAULT 0;
    DECLARE v_error_msg  VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Create the task assignment
        INSERT INTO `HOUSEKEEPING_T` (
            `POND_ID`, `FARM_ID`, `JOB_ID`, `TASK_TYPE`, `TASK_DETAIL`,
            `AREA`, `ASSIGNED_TO`, `ASSIGNED_BY`, `ASSIGNED_DATE`, `DUE_DATE`,
            `COMPLETED`, `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_farm_id, p_job_id, p_task_type, p_task_detail,
            p_area, p_assigned_to, p_assigned_by, p_assigned_date, p_due_date,
            0, NOW(), p_created_by
        );
        SET v_hk_id = LAST_INSERT_ID();

        -- 2. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'HOUSEKEEPING_T', v_hk_id, 'INSERT',
            JSON_OBJECT(
                'FARM_ID',     p_farm_id,
                'POND_ID',     IFNULL(p_pond_id, 'FARM_WIDE'),
                'TASK_TYPE',   p_task_type,
                'ASSIGNED_TO', p_assigned_to,
                'DUE_DATE',    p_due_date
            ),
            p_created_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — HK_ID: ', v_hk_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 8: sp_complete_task
-- PURPOSE: Marks a HOUSEKEEPING_T task as complete with staff sign-off.
--          Records who actually completed it, completion notes, and
--          optional chemical usage. Full audit trail.
-- USAGE:   CALL sp_complete_task(15, 7, 'Fed all ponds successfully',
--                NULL, 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_complete_task`(
    IN  p_hk_id            INT,
    IN  p_completed_by     INT,
    IN  p_completion_notes TEXT,
    IN  p_chemicals_used   VARCHAR(255),
    IN  p_performed_by     INT,
    OUT p_result_message   VARCHAR(255)
)
BEGIN
    DECLARE v_old_status   TINYINT DEFAULT 0;
    DECLARE v_error_msg    VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Lock the task row and capture current state
        SELECT `COMPLETED`
        INTO   v_old_status
        FROM   `HOUSEKEEPING_T`
        WHERE  `HK_ID` = p_hk_id FOR UPDATE;

        -- 2. Prevent double-completion
        IF v_old_status = 1 THEN
            SET p_result_message = CONCAT('ERROR — Task ', p_hk_id, ' is already completed');
            ROLLBACK;
        ELSE
            -- 3. Mark task as completed
            UPDATE `HOUSEKEEPING_T`
            SET    `COMPLETED`        = 1,
                   `COMPLETED_BY`     = p_completed_by,
                   `COMPLETED_ON`     = NOW(),
                   `COMPLETION_NOTES` = p_completion_notes,
                   `CHEMICALS_USED`   = IFNULL(p_chemicals_used, `CHEMICALS_USED`),
                   `UPDATED_ON`       = NOW(),
                   `UPDATED_BY`       = p_performed_by
            WHERE  `HK_ID`           = p_hk_id;

            -- 4. Audit trail
            INSERT INTO `AUDIT_LOG_T` (
                `TABLE_NAME`, `RECORD_ID`, `ACTION`,
                `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
            ) VALUES (
                'HOUSEKEEPING_T', p_hk_id, 'UPDATE',
                JSON_OBJECT('COMPLETED', 0),
                JSON_OBJECT('COMPLETED', 1, 'COMPLETED_BY', p_completed_by,
                            'CHEMICALS', IFNULL(p_chemicals_used, 'NONE')),
                p_performed_by, NOW()
            );

            COMMIT;
            SET p_result_message = CONCAT('SUCCESS — Task ', p_hk_id, ' completed');
        END IF;
END$$

-- ---------------------------------------------------------------------------
-- SP 9: sp_upsert_app_setting
-- PURPOSE: Inserts a new application setting or updates an existing one.
--          Uses INSERT ... ON DUPLICATE KEY UPDATE pattern on the unique
--          key (SETTING_KEY, USER_ID). Full audit trail included.
--          Pass USER_ID = NULL for system-wide defaults.
-- USAGE:   CALL sp_upsert_app_setting(NULL, 'THEME_MODE', 'DARK', 'STRING',
--                'DISPLAY', 'UI theme preference', 0, 5, @result);
--          CALL sp_upsert_app_setting(3, 'LANGUAGE', 'hi', 'STRING',
--                'DISPLAY', 'User language override', 0, 3, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_upsert_app_setting`(
    IN  p_user_id           INT,
    IN  p_setting_key       VARCHAR(100),
    IN  p_setting_value     TEXT,
    IN  p_data_type         VARCHAR(10),
    IN  p_setting_group     VARCHAR(50),
    IN  p_description       VARCHAR(255),
    IN  p_is_system         TINYINT,
    IN  p_performed_by      INT,
    OUT p_result_message    VARCHAR(255)
)
BEGIN
    DECLARE v_setting_id   INT DEFAULT 0;
    DECLARE v_old_value    TEXT DEFAULT NULL;
    DECLARE v_action       VARCHAR(10) DEFAULT 'INSERT';
    DECLARE v_error_msg    VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Check if setting already exists for this user+key
        SELECT `APP_SETTING_ID`, `SETTING_VALUE`
        INTO   v_setting_id, v_old_value
        FROM   `APP_SETTING_T`
        WHERE  `SETTING_KEY` = p_setting_key
          AND  ((`USER_ID` IS NULL AND p_user_id IS NULL) OR `USER_ID` = p_user_id)
        LIMIT 1;

        IF v_setting_id > 0 THEN
            -- UPDATE existing setting
            SET v_action = 'UPDATE';
            UPDATE `APP_SETTING_T`
            SET    `SETTING_VALUE`  = p_setting_value,
                   `DATA_TYPE`     = IFNULL(p_data_type, `DATA_TYPE`),
                   `SETTING_GROUP` = IFNULL(p_setting_group, `SETTING_GROUP`),
                   `DESCRIPTION`   = IFNULL(p_description, `DESCRIPTION`),
                   `UPDATED_ON`    = NOW(),
                   `UPDATED_BY`    = p_performed_by
            WHERE  `APP_SETTING_ID` = v_setting_id;
        ELSE
            -- INSERT new setting
            INSERT INTO `APP_SETTING_T` (
                `USER_ID`, `SETTING_KEY`, `SETTING_VALUE`, `DATA_TYPE`,
                `SETTING_GROUP`, `DESCRIPTION`, `IS_SYSTEM`,
                `ENABLED`, `CREATED_ON`, `CREATED_BY`
            ) VALUES (
                p_user_id, p_setting_key, p_setting_value,
                IFNULL(p_data_type, 'STRING'),
                p_setting_group, p_description, IFNULL(p_is_system, 0),
                1, NOW(), p_performed_by
            );
            SET v_setting_id = LAST_INSERT_ID();
        END IF;

        -- 2. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'APP_SETTING_T', v_setting_id, v_action,
            IF(v_action = 'UPDATE', JSON_OBJECT('VALUE', v_old_value), NULL),
            JSON_OBJECT(
                'KEY',    p_setting_key,
                'VALUE',  p_setting_value,
                'USER_ID', IFNULL(p_user_id, 'SYSTEM_WIDE')
            ),
            p_performed_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — ', v_action, ' APP_SETTING_ID: ', v_setting_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 10: sp_upsert_device_setting
-- PURPOSE: Inserts a new device setting or updates an existing one.
--          Uses the unique key (SETTING_KEY, DEVICE_ID) to decide
--          insert vs update. Resets IS_SYNCED to 0 on every change
--          so the system knows to push the update to the physical device.
--          Full audit trail included.
-- USAGE:   CALL sp_upsert_device_setting(1, 'DATA_PUSH_INTERVAL_SEC', '300',
--                'INTEGER', 'CONNECTIVITY', 'Seconds between data pushes', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_upsert_device_setting`(
    IN  p_device_id         INT,
    IN  p_setting_key       VARCHAR(100),
    IN  p_setting_value     TEXT,
    IN  p_data_type         VARCHAR(10),
    IN  p_setting_group     VARCHAR(50),
    IN  p_description       VARCHAR(255),
    IN  p_performed_by      INT,
    OUT p_result_message    VARCHAR(255)
)
BEGIN
    DECLARE v_setting_id   INT DEFAULT 0;
    DECLARE v_old_value    TEXT DEFAULT NULL;
    DECLARE v_action       VARCHAR(10) DEFAULT 'INSERT';
    DECLARE v_error_msg    VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. Check if setting already exists for this device+key
        SELECT `DEVICE_SETTING_ID`, `SETTING_VALUE`
        INTO   v_setting_id, v_old_value
        FROM   `DEVICE_SETTING_T`
        WHERE  `DEVICE_ID`   = p_device_id
          AND  `SETTING_KEY` = p_setting_key
        LIMIT 1;

        IF v_setting_id > 0 THEN
            -- UPDATE existing setting — reset sync flag so device gets the new value
            SET v_action = 'UPDATE';
            UPDATE `DEVICE_SETTING_T`
            SET    `SETTING_VALUE`  = p_setting_value,
                   `DATA_TYPE`     = IFNULL(p_data_type, `DATA_TYPE`),
                   `SETTING_GROUP` = IFNULL(p_setting_group, `SETTING_GROUP`),
                   `DESCRIPTION`   = IFNULL(p_description, `DESCRIPTION`),
                   `IS_SYNCED`     = 0,
                   `UPDATED_ON`    = NOW(),
                   `UPDATED_BY`    = p_performed_by
            WHERE  `DEVICE_SETTING_ID` = v_setting_id;
        ELSE
            -- INSERT new setting
            INSERT INTO `DEVICE_SETTING_T` (
                `DEVICE_ID`, `SETTING_KEY`, `SETTING_VALUE`, `DATA_TYPE`,
                `SETTING_GROUP`, `DESCRIPTION`, `IS_SYNCED`,
                `ENABLED`, `CREATED_ON`, `CREATED_BY`
            ) VALUES (
                p_device_id, p_setting_key, p_setting_value,
                IFNULL(p_data_type, 'STRING'),
                p_setting_group, p_description, 0,
                1, NOW(), p_performed_by
            );
            SET v_setting_id = LAST_INSERT_ID();
        END IF;

        -- 2. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'DEVICE_SETTING_T', v_setting_id, v_action,
            IF(v_action = 'UPDATE', JSON_OBJECT('VALUE', v_old_value, 'SYNCED', 1), NULL),
            JSON_OBJECT(
                'KEY',       p_setting_key,
                'VALUE',     p_setting_value,
                'DEVICE_ID', p_device_id,
                'SYNCED',    0
            ),
            p_performed_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — ', v_action, ' DEVICE_SETTING_ID: ', v_setting_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 11: sp_add_pond_lease
-- PURPOSE: Creates a new lease agreement record for a pond.
--          Automatically sets POND_T.OWNERSHIP_TYPE = 'LEASED'.
--          If an ACTIVE lease already exists, marks it as RENEWED before
--          inserting the new lease — only one ACTIVE lease per pond at a time.
--          Full audit trail included.
-- USAGE:   CALL sp_add_pond_lease(2, 'Ramesh Kumar', '9876543210',
--                'ramesh@email.com', '123 Main St, Chennai',
--                '2024-01-01', '2025-12-31', 120000.00, 'INR', 'YEARLY',
--                '2025-10-01', '/docs/lease_pond2.pdf', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_add_pond_lease`(
    IN  p_pond_id                INT,
    IN  p_lessor_name            VARCHAR(100),
    IN  p_lessor_contact         VARCHAR(20),
    IN  p_lessor_email           VARCHAR(100),
    IN  p_lessor_address         VARCHAR(255),
    IN  p_lease_start_date       DATE,
    IN  p_lease_end_date         DATE,
    IN  p_lease_amount           DECIMAL(15,2),
    IN  p_lease_currency         CHAR(3),
    IN  p_payment_frequency      VARCHAR(20),
    IN  p_renewal_reminder_date  DATE,
    IN  p_lease_document_path    VARCHAR(255),
    IN  p_created_by             INT,
    OUT p_result_message         VARCHAR(255)
)
BEGIN
    DECLARE v_lease_id       INT DEFAULT 0;
    DECLARE v_old_lease_id   INT DEFAULT 0;
    DECLARE v_error_msg      VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. If an ACTIVE lease already exists for this pond, mark it as RENEWED
        SELECT `LEASE_ID`
        INTO   v_old_lease_id
        FROM   `POND_LEASE_T`
        WHERE  `POND_ID`      = p_pond_id
          AND  `LEASE_STATUS` = 'ACTIVE'
          AND  `ENABLED`      = 1
        LIMIT 1;

        IF v_old_lease_id > 0 THEN
            UPDATE `POND_LEASE_T`
            SET    `LEASE_STATUS` = 'RENEWED',
                   `UPDATED_ON`  = NOW(),
                   `UPDATED_BY`  = p_created_by
            WHERE  `LEASE_ID`    = v_old_lease_id;
        END IF;

        -- 2. Insert the new lease record
        INSERT INTO `POND_LEASE_T` (
            `POND_ID`, `LESSOR_NAME`, `LESSOR_CONTACT`, `LESSOR_EMAIL`,
            `LESSOR_ADDRESS`, `LEASE_START_DATE`, `LEASE_END_DATE`,
            `LEASE_AMOUNT`, `LEASE_CURRENCY`, `PAYMENT_FREQUENCY`,
            `LEASE_STATUS`, `RENEWAL_REMINDER_DATE`, `LEASE_DOCUMENT_PATH`,
            `ENABLED`, `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_lessor_name, p_lessor_contact, p_lessor_email,
            p_lessor_address, p_lease_start_date, p_lease_end_date,
            p_lease_amount, IFNULL(p_lease_currency, 'INR'),
            IFNULL(p_payment_frequency, 'YEARLY'),
            'ACTIVE', p_renewal_reminder_date, p_lease_document_path,
            1, NOW(), p_created_by
        );
        SET v_lease_id = LAST_INSERT_ID();

        -- 3. Ensure POND_T reflects leased ownership
        UPDATE `POND_T`
        SET    `OWNERSHIP_TYPE` = 'LEASED',
               `UPDATED_ON`    = NOW(),
               `UPDATED_BY`    = p_created_by
        WHERE  `POND_ID`       = p_pond_id;

        -- 4. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'POND_LEASE_T', v_lease_id, 'INSERT',
            IF(v_old_lease_id > 0,
               JSON_OBJECT('PREVIOUS_LEASE_ID', v_old_lease_id, 'STATUS', 'RENEWED'),
               NULL),
            JSON_OBJECT(
                'POND_ID',      p_pond_id,
                'LESSOR',       p_lessor_name,
                'START',        p_lease_start_date,
                'END',          p_lease_end_date,
                'AMOUNT',       p_lease_amount,
                'FREQUENCY',    IFNULL(p_payment_frequency, 'YEARLY')
            ),
            p_created_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — LEASE_ID: ', v_lease_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 12: sp_add_pond_permit
-- PURPOSE: Creates a new regulatory permit record for a public pond.
--          If an ACTIVE permit of the same type already exists, marks it as
--          EXPIRED before inserting the new one.
--          Full audit trail included.
-- USAGE:   CALL sp_add_pond_permit(3, 'AQ-2024-TN-00421', 'AQUACULTURE',
--                'Tamil Nadu Fisheries Dept', '2024-01-15', '2025-01-14',
--                '2024-11-01', 5000.00, 'INR',
--                '/docs/permit_pond3.pdf', 5, @result);
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_add_pond_permit`(
    IN  p_pond_id                INT,
    IN  p_permit_number          VARCHAR(64),
    IN  p_permit_type            VARCHAR(20),
    IN  p_issuing_authority      VARCHAR(150),
    IN  p_issue_date             DATE,
    IN  p_expiry_date            DATE,
    IN  p_renewal_reminder_date  DATE,
    IN  p_permit_fee             DECIMAL(12,2),
    IN  p_fee_currency           CHAR(3),
    IN  p_permit_document_path   VARCHAR(255),
    IN  p_created_by             INT,
    OUT p_result_message         VARCHAR(255)
)
BEGIN
    DECLARE v_permit_id      INT DEFAULT 0;
    DECLARE v_old_permit_id  INT DEFAULT 0;
    DECLARE v_error_msg      VARCHAR(255);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result_message = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    START TRANSACTION;

        -- 1. If an ACTIVE permit of the same type exists, mark it as EXPIRED
        SELECT `PERMIT_ID`
        INTO   v_old_permit_id
        FROM   `POND_PUBLIC_PERMIT_T`
        WHERE  `POND_ID`        = p_pond_id
          AND  `PERMIT_TYPE`    = p_permit_type
          AND  `PERMIT_STATUS`  = 'ACTIVE'
          AND  `ENABLED`        = 1
        LIMIT 1;

        IF v_old_permit_id > 0 THEN
            UPDATE `POND_PUBLIC_PERMIT_T`
            SET    `PERMIT_STATUS` = 'EXPIRED',
                   `UPDATED_ON`   = NOW(),
                   `UPDATED_BY`   = p_created_by
            WHERE  `PERMIT_ID`    = v_old_permit_id;
        END IF;

        -- 2. Insert the new permit record
        INSERT INTO `POND_PUBLIC_PERMIT_T` (
            `POND_ID`, `PERMIT_NUMBER`, `PERMIT_TYPE`, `ISSUING_AUTHORITY`,
            `ISSUE_DATE`, `EXPIRY_DATE`, `PERMIT_STATUS`,
            `RENEWAL_REMINDER_DATE`, `PERMIT_FEE`, `FEE_CURRENCY`,
            `PERMIT_DOCUMENT_PATH`,
            `ENABLED`, `CREATED_ON`, `CREATED_BY`
        ) VALUES (
            p_pond_id, p_permit_number,
            IFNULL(p_permit_type, 'AQUACULTURE'),
            p_issuing_authority, p_issue_date, p_expiry_date,
            'ACTIVE', p_renewal_reminder_date,
            p_permit_fee, IFNULL(p_fee_currency, 'INR'),
            p_permit_document_path,
            1, NOW(), p_created_by
        );
        SET v_permit_id = LAST_INSERT_ID();

        -- 3. Audit trail
        INSERT INTO `AUDIT_LOG_T` (
            `TABLE_NAME`, `RECORD_ID`, `ACTION`,
            `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
        ) VALUES (
            'POND_PUBLIC_PERMIT_T', v_permit_id, 'INSERT',
            IF(v_old_permit_id > 0,
               JSON_OBJECT('PREVIOUS_PERMIT_ID', v_old_permit_id, 'STATUS', 'EXPIRED'),
               NULL),
            JSON_OBJECT(
                'POND_ID',     p_pond_id,
                'PERMIT_NO',   p_permit_number,
                'TYPE',        IFNULL(p_permit_type, 'AQUACULTURE'),
                'AUTHORITY',   IFNULL(p_issuing_authority, 'N/A'),
                'EXPIRY',      p_expiry_date
            ),
            p_created_by, NOW()
        );

    COMMIT;
    SET p_result_message = CONCAT('SUCCESS — PERMIT_ID: ', v_permit_id);
END$$

-- ---------------------------------------------------------------------------
-- SP 13: sp_record_batch
-- PURPOSE: Records a fingerling delivery into a pond with ONE-DAY AGGREGATION.
--          All deliveries for the same species + pond on the same calendar
--          date are merged into a single BATCH_T row.
--
--   CASE A — No batch for (species + pond + date) today → INSERT new row.
--            Increment POND_T.CURRENT_FISH_COUNT. Write AUDIT_LOG_T.
--
--   CASE B — Batch exists and BATCH_STATUS = OPEN → ADD p_quantity.
--            Increment POND_T.CURRENT_FISH_COUNT. Write AUDIT_LOG_T.
--
--   CASE C — Batch exists but BATCH_STATUS = CLOSED → Return error.
--
-- USAGE:   CALL sp_record_batch(1, 7, CURDATE(), 50000, 'Morning delivery', 5, @result);
--          SELECT @result;
-- ---------------------------------------------------------------------------
CREATE PROCEDURE `sp_record_batch`(
    IN  p_species_id  INT,
    IN  p_pond_id     INT,
    IN  p_batch_date  DATE,
    IN  p_quantity    INT,
    IN  p_notes       TEXT,
    IN  p_done_by     INT,
    OUT p_result      VARCHAR(255)
)
sp_record_batch: BEGIN

    DECLARE v_batch_id    INT         DEFAULT 0;
    DECLARE v_status      VARCHAR(10) DEFAULT NULL;
    DECLARE v_qty_before  INT         DEFAULT 0;
    DECLARE v_error_msg   VARCHAR(255);

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
        ROLLBACK;
        SET p_result = CONCAT('ROLLBACK — Error: ', v_error_msg);
    END;

    -- Validation
    IF p_quantity IS NULL OR p_quantity <= 0 THEN
        SET p_result = 'ERROR — quantity must be a positive number';
        LEAVE sp_record_batch;
    END IF;

    IF p_species_id IS NULL OR p_pond_id IS NULL OR p_batch_date IS NULL THEN
        SET p_result = 'ERROR — species_id, pond_id, and batch_date are required';
        LEAVE sp_record_batch;
    END IF;

    START TRANSACTION;

        -- Check if batch exists for this species + pond + date
        SELECT `BATCH_ID`, `BATCH_STATUS`, `QUANTITY`
        INTO   v_batch_id, v_status, v_qty_before
        FROM   `BATCH_T`
        WHERE  `SPECIES_ID` = p_species_id
          AND  `POND_ID`    = p_pond_id
          AND  `BATCH_DATE` = p_batch_date
          AND  `ENABLED`    = 1
        LIMIT 1
        FOR UPDATE;

        -- CASE C: CLOSED — reject
        IF v_batch_id > 0 AND v_status = 'CLOSED' THEN

            ROLLBACK;
            SET p_result = CONCAT(
                'ERROR — BATCH_ID ', v_batch_id,
                ' is CLOSED. No additions allowed.'
            );

        -- CASE B: OPEN — add quantity
        ELSEIF v_batch_id > 0 AND v_status = 'OPEN' THEN

            UPDATE `BATCH_T`
            SET    `QUANTITY`   = `QUANTITY` + p_quantity,
                   `NOTES`      = CASE
                                      WHEN p_notes IS NOT NULL
                                      THEN CONCAT(IFNULL(`NOTES`,''), ' | ', p_notes)
                                      ELSE `NOTES`
                                  END,
                   `UPDATED_ON` = NOW(),
                   `UPDATED_BY` = p_done_by
            WHERE  `BATCH_ID`   = v_batch_id;

            -- Increment pond fish count
            UPDATE `POND_T`
            SET    `CURRENT_FISH_COUNT` = `CURRENT_FISH_COUNT` + p_quantity,
                   `UPDATED_ON`        = NOW(),
                   `UPDATED_BY`        = p_done_by
            WHERE  `POND_ID`           = p_pond_id;

            -- Audit
            INSERT INTO `AUDIT_LOG_T` (
                `TABLE_NAME`, `RECORD_ID`, `ACTION`,
                `OLD_VALUES`, `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
            ) VALUES (
                'BATCH_T', v_batch_id, 'UPDATE',
                JSON_OBJECT('QUANTITY', v_qty_before),
                JSON_OBJECT('QUANTITY', v_qty_before + p_quantity, 'ADDED', p_quantity),
                p_done_by, NOW()
            );

            COMMIT;
            SET p_result = CONCAT(
                'SUCCESS — Added ', p_quantity, ' to BATCH_ID ', v_batch_id,
                '. New total: ', v_qty_before + p_quantity
            );

        -- CASE A: No batch today — create new
        ELSE

            INSERT INTO `BATCH_T` (
                `SPECIES_ID`, `POND_ID`, `BATCH_DATE`,
                `QUANTITY`, `BATCH_STATUS`, `NOTES`,
                `ENABLED`, `CREATED_ON`, `CREATED_BY`
            ) VALUES (
                p_species_id, p_pond_id, p_batch_date,
                p_quantity, 'OPEN', p_notes,
                1, NOW(), p_done_by
            );
            SET v_batch_id = LAST_INSERT_ID();

            -- Increment pond fish count
            UPDATE `POND_T`
            SET    `CURRENT_FISH_COUNT` = `CURRENT_FISH_COUNT` + p_quantity,
                   `UPDATED_ON`        = NOW(),
                   `UPDATED_BY`        = p_done_by
            WHERE  `POND_ID`           = p_pond_id;

            -- Audit
            INSERT INTO `AUDIT_LOG_T` (
                `TABLE_NAME`, `RECORD_ID`, `ACTION`,
                `NEW_VALUES`, `CHANGED_BY`, `CREATED_ON`
            ) VALUES (
                'BATCH_T', v_batch_id, 'INSERT',
                JSON_OBJECT(
                    'SPECIES_ID', p_species_id,
                    'POND_ID',    p_pond_id,
                    'BATCH_DATE', p_batch_date,
                    'QUANTITY',   p_quantity
                ),
                p_done_by, NOW()
            );

            COMMIT;
            SET p_result = CONCAT(
                'SUCCESS — BATCH_ID: ', v_batch_id,
                ', Quantity: ', p_quantity,
                ', Date: ', p_batch_date
            );

        END IF;

END$$

DELIMITER ;

-- =============================================================================
-- SCHEDULED EVENT — AUTOMATIC SENSOR DATA ARCHIVAL
-- =============================================================================
-- Runs sp_archive_sensor_data every 4 hours to keep SENSOR_REALTIME_T lean.
-- Requires: SET GLOBAL event_scheduler = ON; (run once on server)
-- =============================================================================

SET GLOBAL event_scheduler = ON;

CREATE EVENT `ev_run_archival_job`
ON SCHEDULE EVERY 4 HOUR
STARTS CURRENT_TIMESTAMP
DO
  CALL sp_archive_sensor_data(@_archive_result);

-- =============================================================================
-- END OF SCHEMA — FISH FARM MANAGEMENT SYSTEM V2.0
-- =============================================================================
