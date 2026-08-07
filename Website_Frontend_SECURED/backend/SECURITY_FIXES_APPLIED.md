# Security fixes applied — 2026-08-06

Scope: `backend/` only. Nothing in `Website Frontend/` or `database/` was touched.
Every route path, function name, and response field kept unless explicitly noted below —
this was a targeted patch, not a rewrite.

## Files changed
- `backend/app.py`
- `backend/security.py`
- `backend/db.py`
- `backend/requirements.txt`
- `backend/.env.example`
- `backend/.gitignore`
- `backend/blueprints/farms.py`
- `backend/blueprints/sensors.py`
- `backend/blueprints/medical.py`
- `backend/blueprints/visitors.py`

Untouched: `blueprints/dashboard.py`, `blueprints/fish.py`, `blueprints/staff.py`,
`blueprints/settings.py`, `blueprints/accounting.py`, `blueprints/reports.py`,
`archive_worker.py`, `init_db.py`, `test_real_world.py`, `app-state.js`.

## What changed and why (search the code for "SECURITY FIX" / "BUG FIX" comments — every change is commented inline at the exact line it applies to)

1. **`app.py` signup** — `ROLE_ID` hardcoded to `1` (SUPER_ADMIN) → now `2` (FARMER).
   Existing accounts that got ROLE_ID 1 by accident need a manual fix — audit
   `SELECT LOGIN_ID, LOGIN_EMAIL FROM LOGIN_T WHERE ROLE_ID = 1;` and correct
   any that shouldn't be admin.
2. **`security.py`** — removed the `role_id == 1` bypass from `role_required()`
   and `get_user_role_context()` (this is what made #1 catastrophic — it let
   every wrongly-admin'd user pass every admin-only check).
3. **`app.py` forgot-password** — no longer resets the password immediately
   and returns it in the response. Now issues a time-limited reset TOKEN
   (`LOGIN_T.RESET_TOKEN`/`RESET_EXPIRES` — columns that already existed,
   unused). Added a new endpoint, `POST /api/auth/reset-password`, that
   consumes the token and sets the new password. **You'll need a small
   frontend page/form for this if you want end users to use it** — it wasn't
   wired up before either (the old forgot-password.html has no fetch calls),
   so nothing that worked before is broken.
4. **`.gitignore`** — added `.env`. Check your git history — see the note left
   in the file itself.
5. **`security.py` JWT_SECRET** — no more hardcoded fallback string; required
   outside `FLASK_ENV=development`.
6. **`blueprints/sensors.py` `/reading`** — now requires an `X-Device-Key`
   header matching `DEVICE_INGEST_KEY` in `.env`. **You must set
   `DEVICE_INGEST_KEY`** and configure the same value on whatever is currently
   POSTing to this endpoint (ESP32 firmware / your test simulator), or it will
   start returning 401.
7. **Rate limiting added** (`flask-limiter`, new dependency) on
   `/api/auth/signup`, `/login`, `/send-otp`, `/verify-otp`,
   `/forgot-password`, `/reset-password`, plus a global 300/hour default.
   Run `pip install -r requirements.txt` again after pulling this.
8. **`send-otp`** — `debugOtp` in the response is now only present when
   `FLASK_ENV=development`.
9. **`app.py` bottom** — `debug=True` → tied to `FLASK_ENV`.
10. **CORS** — `origins: "*"` → reads `ALLOWED_ORIGINS` from `.env`
    (comma-separated). **Set this or your frontend will stop being able to
    call the API** outside development mode.
11. **`security.py` `token_required`** — dropped the `?token=` URL fallback
    (header-only now); added a live `ENABLED` check so disabling a user takes
    effect immediately instead of waiting out the JWT's 24h expiry.
12. **Ownership bug (found while patching, not in the original list)**:
    `farms.py` and `medical.py` had `is_admin = (... or roleId == 2)` —
    `2` is FARMER, not admin, so every farmer was seeing/deleting everyone's
    data. Fixed in both files (5 occurrences).
13. **Hardcoded backdoor (also found while patching)**: `visitors.py` had
    `user_id in [1, 15]` unconditionally granting admin access to whichever
    accounts have those two IDs, regardless of role. Removed.
14. **`sensors.py` `get_devices`** — ownership filter was
    `WHERE f.USER_ID = %s OR d.ENABLED = 1`, and almost every device is
    enabled, so the filter showed everyone's devices to everyone. Fixed to
    `WHERE f.USER_ID = %s`.
15. **IDOR fixes**: `farms.py delete_pond` and `sensors.py delete_device` had
    no ownership check at all (any logged-in user could delete any pond/device
    by ID). Both now verify the record belongs to the requester, unless
    SUPER_ADMIN.
16. **`app.py` login errors** — raw DB error text (with setup hints) only
    returned to the client in `FLASK_ENV=development`; generic message in
    production, full detail still printed server-side.
17. **`log_security_event()`** — was writing to `SECURITY_LOG_T`, which
    doesn't exist in `fish_farm_schema.sql`, so every call silently failed
    (no audit trail existed despite the code looking like it logged
    everything). Now writes to the real `LOGIN_LOG_T` table.
18. **`db.py`** — added connection pooling via `DBUtils.PooledDB` (falls back
    to the old per-query-connection behavior automatically if `DBUtils` isn't
    installed, so a deploy that hasn't run `pip install` yet won't break).
19. **Dead code cleanup**: `farms.py delete_pond` and `sensors.py
    delete_device` referenced `SENSOR_READINGS_HIST_T`, `WATER_SAMPLING_T`,
    `FEEDING_LOG_T`, `HARVEST_LOG_T`, `TREATMENT_LOG_T` — none of these exist
    in the schema, so these deletes always silently no-op'd. Replaced with
    the real tables (`SENSOR_REALTIME_T`, `SENSOR_ARCHIVE_T`) where an
    equivalent exists.
20. **`sensors.py` `/public/live-telemetry`** — queried a nonexistent
    `TELEMETRY_T` table (always fell back to "N/A"). Pointed at the real
    `SENSOR_REALTIME_T` table.

## Before you redeploy — checklist
- [ ] `pip install -r requirements.txt` (adds `flask-limiter`, `DBUtils`)
- [ ] Set `ALLOWED_ORIGINS` in `.env` (your frontend's real origin(s))
- [ ] Set `DEVICE_INGEST_KEY` in `.env` + update whatever posts to `/api/sensors/reading`
- [ ] Confirm `JWT_SECRET` is set (app now refuses to start without it outside dev)
- [ ] Audit `SELECT LOGIN_ID, LOGIN_EMAIL, ROLE_ID FROM LOGIN_T;` — fix any
      accounts that ended up as ROLE_ID 1 by accident from the old signup bug
- [ ] Run `git log --all --full-history -- backend/.env` — rotate DB password
      and JWT_SECRET if it shows up in history
