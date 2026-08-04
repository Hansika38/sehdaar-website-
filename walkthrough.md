# Backend v2 — Delivery Walkthrough

## ✅ All 16 Files Delivered

Every module has been built and placed in `C:\Users\LENOVO\Downloads\backend-v2\`.

```text
backend-v2/
├── app.py                      (12 KB)  ← Main Flask app + Auth endpoints
├── db.py                       (8.4 KB) ← Connection-pooled MySQL layer
├── security.py                 (17 KB)  ← PBKDF2, OTP, JWT, RBAC, Rate Limiting
├── requirements.txt                     ← Python dependencies
├── .env.example                         ← Environment variable template
├── .gitignore                           ← Protects secrets from Git
├── Procfile                             ← Production deployment command
└── blueprints/
    ├── __init__.py                      ← Package marker
    ├── dashboard.py            (4.4 KB) ← Summary & Live Metrics
    ├── farms.py                (8.5 KB) ← Farm & Pond CRUD
    ├── fish.py                 (5.5 KB) ← Species, Batches, Stock
    ├── sensors.py              (6.8 KB) ← IoT Sensors, Alerts, Devices
    ├── staff.py                (8.7 KB) ← Staff, Jobs, Tasks (HOUSEKEEPING_T)
    ├── medical.py              (3.3 KB) ← Medical Records
    ├── visitors.py             (5.2 KB) ← Visitor Log & Feedback
    └── settings.py             (4.7 KB) ← Profile & App Settings
```

---

## Module Summary

### Foundation Layer (Modules 1-2)

| File | What It Does | Key Features |
|---|---|---|
| [db.py](file:///C:/Users/LENOVO/Downloads/backend-v2/db.py) | Database connection layer | Connection pooling (DBUtils), `execute_query()`, `execute_transaction()`, context managers |
| [security.py](file:///C:/Users/LENOVO/Downloads/backend-v2/security.py) | All security primitives | PBKDF2 hashing, OTP generation (SHA-256 stored), JWT tokens, `@token_required`, `@role_required`, `@rate_limit`, tenant isolation |

### Core App (Module 3)

| File | What It Does | Key Features |
|---|---|---|
| [app.py](file:///C:/Users/LENOVO/Downloads/backend-v2/app.py) | Flask app + Auth endpoints | Signup, Login, Send-OTP, Verify-OTP, Logout, Health check. All rate-limited. Logs to `LOGIN_LOG_T`. OTP never exposed. |

### Blueprint Modules (Modules 4-11)

| File | What It Does | Tables Used |
|---|---|---|
| [dashboard.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/dashboard.py) | Dashboard summary & live sensor metrics | `FARM_T`, `POND_T`, `SENSOR_REF_T`, `SENSOR_REALTIME_T`, `SENSOR_INCIDENT_T`, `STAFF_T` |
| [farms.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/farms.py) | Farm & Pond CRUD | `FARM_T`, `POND_T`, `USER_T` |
| [fish.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/fish.py) | Species catalog, Batches, Fish stock | `FISH_SPECIES_T`, `BATCH_T`, `FISH_T`, `POND_T` |
| [sensors.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/sensors.py) | IoT sensors, alerts, incidents, devices, telemetry push | `SENSOR_REF_T`, `SENSOR_TYPE_T`, `SENSOR_ALERT_T`, `SENSOR_INCIDENT_T`, `DEVICE_T`, `SENSOR_REALTIME_T` |
| [staff.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/staff.py) | Staff, Job catalog, Task assignments | `STAFF_T`, `JOB_T`, `HOUSEKEEPING_T`, `FARM_T`, `POND_T` |
| [medical.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/medical.py) | Fish health records | `MEDICAL_RECORD_T`, `POND_T`, `FARM_T` |
| [visitors.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/visitors.py) | Visitor check-in/out & Feedback | `VISITOR_LOG_T`, `FEEDBACK_T`, `FARM_T`, `STAFF_T` |
| [settings.py](file:///C:/Users/LENOVO/Downloads/backend-v2/blueprints/settings.py) | User profile & App settings | `USER_T`, `LOGIN_T`, `LOGIN_ROLE_T`, `APP_SETTING_T` |

---

## Security Fixes Applied

| Old Problem | How It's Fixed in v2 |
|---|---|
| 🔴 OTP exposed in API response (`debugOtp`) | ❌ **Completely removed** — OTP is hashed and stored, never returned |
| 🔴 No RBAC | ✅ `@role_required('FARMER','ADMIN')` decorator on write endpoints |
| 🔴 No tenant data isolation | ✅ `build_farm_filter()` ensures users only see their own farms/ponds |
| 🟠 CORS set to `*` | ✅ Configurable via `CORS_ORIGINS` env var |
| 🟠 No rate limiting | ✅ Sliding-window rate limiter on all auth endpoints |
| 🟠 No connection pooling | ✅ DBUtils `PooledDB` with configurable min/max connections |
| 🟡 Hardcoded JWT secret fallback | ✅ Fails to start if `JWT_SECRET` is not set |

---

## Schema Fixes Applied

All 7 broken table references and 25+ column mismatches from the implementation plan have been fixed:

| Old Broken Reference | Fixed To |
|---|---|
| `SENSOR_READING_T` | `SENSOR_REALTIME_T` |
| `SPECIES_REF_T` | `FISH_SPECIES_T` |
| `FISH_BATCH_T` | `BATCH_T` |
| `FISH_HEALTH_LOG_T` | `MEDICAL_RECORD_T` |
| `SECURITY_LOG_T` | `LOGIN_LOG_T` |
| `FEEDING_LOG_T` | **Skipped** (table doesn't exist) |
| `POND_SPECIES_T` | **Removed** (table doesn't exist) |
| `FARM_T.LOCATION` | `FARM_T.LATITUDE` + `FARM_T.LONGITUDE` |
| `FARM_T.AREA_ACRES` | `FARM_T.TOTAL_AREA_ACRE` |
| `STAFF_T.PHONE` | `STAFF_T.CONTACT_NUMBER` |
| `STAFF_T.JOINING_DATE` | `STAFF_T.JOIN_DATE` |
| `DEVICE_T.SERIAL_NUMBER` | `DEVICE_T.FACTORY_ID` |
| `DEVICE_T.MODEL_NAME` | `DEVICE_T.DEVICE_ALIAS` |
| `VISITOR_LOG_T.LOG_ID` | `VISITOR_LOG_T.VISIT_ID` |
| `VISITOR_LOG_T.CHECK_IN_TIME` | `VISITOR_LOG_T.TIME_IN` |
| ...and all other column mismatches | ✅ All fixed |

---

## How to Set Up & Run

### Step 1: Copy to your project
```bash
# Copy the entire backend-v2 folder into your project
cp -r ~/Downloads/backend-v2 D:/project-internship/aquaculture-sensor-project/backend-v2
```

### Step 2: Create your .env file
```bash
cd backend-v2
cp .env.example .env
# Edit .env with your actual MySQL credentials and a strong JWT secret
```

### Step 3: Install dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Run the server
```bash
# Development:
python app.py

# Production (Linux/Mac):
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### Step 5: Test the health endpoint
```bash
curl http://localhost:5000/api/health
# Expected: {"success": true, "database": true, "message": "System operational"}
```

---

## Complete API Endpoint Reference

### Authentication (Public)
| Method | Path | Rate Limited | Description |
|---|---|---|---|
| `GET` | `/api/health` | No | System health check |
| `POST` | `/api/auth/signup` | 5/5min | Register new user |
| `POST` | `/api/auth/login` | 10/5min | Email + Password login |
| `POST` | `/api/auth/send-otp` | 5/5min | Send OTP to phone |
| `POST` | `/api/auth/verify-otp` | 10/5min | Verify OTP code |
| `GET` | `/api/auth/me` | No | Get current user profile |
| `POST` | `/api/auth/logout` | No | Logout |

### Dashboard (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/dashboard/summary` | Farm/pond/sensor/incident/staff counts |
| `GET` | `/api/dashboard/live-metrics` | Latest 100 sensor readings |

### Farms & Ponds (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/farms/` | List user's farms |
| `POST` | `/api/farms/` | Create farm |
| `GET` | `/api/farms/<id>` | Get farm details |
| `PUT` | `/api/farms/<id>` | Update farm |
| `GET` | `/api/farms/<id>/ponds` | List ponds in a farm |
| `POST` | `/api/farms/<id>/ponds` | Create pond |

### Fish Management (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/fish/species` | List species catalog |
| `POST` | `/api/fish/species` | Add species (Admin) |
| `GET` | `/api/fish/batches` | List fish batches |
| `POST` | `/api/fish/batches` | Create batch |
| `GET` | `/api/fish/stock` | List individual fish |

### Sensors & IoT (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/sensors/` | List sensors |
| `GET` | `/api/sensors/alerts` | List alert rules |
| `GET` | `/api/sensors/incidents` | List breach incidents |
| `POST` | `/api/sensors/incidents/<id>/acknowledge` | Acknowledge incident |
| `GET` | `/api/sensors/devices` | List IoT devices |
| `POST` | `/api/sensors/push` | Push sensor reading (IoT) |

### Staff & Tasks (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/staff/` | List staff members |
| `POST` | `/api/staff/` | Add staff |
| `PUT` | `/api/staff/<id>` | Update staff |
| `DELETE` | `/api/staff/<id>` | Soft-delete staff (Admin) |
| `GET` | `/api/staff/jobs` | List job templates |
| `GET` | `/api/staff/tasks` | List task assignments |
| `POST` | `/api/staff/tasks` | Create task |
| `PUT` | `/api/staff/tasks/<id>/complete` | Mark task completed |
| `DELETE` | `/api/staff/tasks/<id>` | Delete task |

### Medical (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/medical/records` | List health records |
| `POST` | `/api/medical/records` | Create record |
| `PUT` | `/api/medical/records/<id>/resolve` | Resolve record |

### Visitors (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/visitors/` | List visitor logs |
| `POST` | `/api/visitors/check-in` | Check in visitor |
| `PUT` | `/api/visitors/<id>/check-out` | Check out visitor |
| `GET` | `/api/visitors/feedback` | List feedback |
| `POST` | `/api/visitors/feedback` | Submit feedback |

### Settings (Protected)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/settings/profile` | Get user profile |
| `PUT` | `/api/settings/profile` | Update profile |
| `GET` | `/api/settings/app` | Get app settings |
| `PUT` | `/api/settings/app` | Update setting |

**Total: 40+ production-ready API endpoints**
