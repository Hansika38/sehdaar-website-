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
---

# Round 2 fixes — 2026-08-06 (later same day)

Scope: `backend/` only, same as round 1. Addresses: real OTP/password-reset
email delivery, and a full audit of the six blueprints not covered in round 1
(`staff.py`, `settings.py`, `accounting.py`, `reports.py`, `fish.py`,
`dashboard.py`), plus the login user-enumeration issue.

## New file
- `backend/mailer.py` — real SMTP email sending (OTP codes + password reset
  links). **Requires SMTP credentials in `.env` to actually send anything**
  (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`) — see
  `.env.example` and `mailer.py`'s docstring for how to get a Gmail App
  Password or use GoDaddy Workspace Email's SMTP. Without these set, sending
  is skipped gracefully (logs to console only) — it won't crash requests.
  **Note on SMS**: no paid SMS gateway account was available to wire up, so
  OTP codes are delivered by email instead of text message. This works
  today at zero extra cost. `send_sms_stub()` in `mailer.py` shows exactly
  where to add Twilio/MSG91 later if you want true SMS.

## Files changed this round
- `backend/app.py` — wired `mailer.py` into `/send-otp` and
  `/forgot-password`; fixed login user-enumeration (see below).
- `backend/.env.example` — added SMTP + `FRONTEND_RESET_URL` variables.
- `backend/blueprints/staff.py`
- `backend/blueprints/settings.py`
- `backend/blueprints/accounting.py`
- `backend/blueprints/reports.py`
- `backend/blueprints/fish.py`
- `backend/blueprints/dashboard.py`

## What changed and why

**Login — user enumeration fixed.** `/login` used to say "Account not
registered" for a nonexistent email but "Invalid email address or password"
for a wrong password — letting an attacker silently test which emails have
accounts. Both cases now return the exact same message/status.

**`staff.py` — 5 endpoints had zero ownership checks** (`update_staff`,
`delete_staff`, `update_task_status`, `update_task`, `delete_task`): any
logged-in user could edit or delete any other farm's staff and tasks by ID.
Added ownership verification (via `STAFF_T`/`HOUSEKEEPING_T` -> `FARM_T.USER_ID`)
to all five, matching the pattern the read endpoints already used. Also
removed two "silently default to `farm_id = 1`" fallbacks in
`create_staff`/`create_task` that could misattach records to a farm the
caller doesn't own — they now return a clear error instead.

**`settings.py`** — fixed a dead query against a nonexistent
`SENSOR_ALERT_T.STATUS` column (now uses `SENSOR_INCIDENT_T`), and added
validation that `roleId` is a real role before the admin role-change
endpoint applies it.

**`accounting.py` — was fundamentally broken, not just insecure.**
`role = request.current_user.get('role')` — the actual JWT field is
`roleName`, so this was always `None`; the admin-only company-wide P&L view
never worked, every user silently got the per-user branch instead (fails
toward *more* restrictive, so not itself a hole, but the feature never ran
correctly for real admins). Separately, the per-user branch filtered leases
with `WHERE l.LESSEE_USER_ID = %s` — that column doesn't exist on
`POND_LEASE_T` in this schema at all, so it always threw. Also queried
`FEEDING_LOG_T` (doesn't exist anywhere in the schema),
`FISH_REPORT_T.HARVEST_WEIGHT_KG`, and `MEDICAL_RECORD_T.COST_INR` — none of
which exist. **There is currently no schema support for feed cost, harvest
revenue, or treatment cost tracking.** Rather than invent numbers from
columns that don't exist, `/summary` now returns real lease-expense figures
(properly scoped by ownership — this endpoint had zero access control
before, any user saw every farm's lease payments) plus an explicit
`dataAvailable` flag marking feed/harvest/medical costs as not yet tracked,
so the frontend can show "not available" instead of a fabricated P&L. Adding
real cost tracking needs a schema change and a product decision on what to
track — that's a bigger conversation than a security patch.

**`reports.py`** — `SENSOR_ALERT_T.STATUS` (doesn't exist) and a wrong join
path (`SENSOR_AREA_T` joined as if it had a `POND_ID` column — it doesn't;
the real path is `SENSOR_REF_T.DEVICE_ID -> DEVICE_T.POND_ID`) meant
`/operational-summary` always threw and returned **raw SQL error text
straight to the client** (`str(e)` with no environment gating, unlike the
login endpoint which was already fixed in round 1 — see "still open" below).
Also fixed `s.COMMONLY_CALLED_NAME` → `s.COMMON_NAME` in `/harvest-forecast`
(same bug, same info-leak-via-crash pattern).

**`fish.py`** — species catalog create/edit/delete had no role restriction
at all: any freshly signed-up user could modify or delete shared reference
data (optimal temperature/pH ranges, species names) that every farm's fish
records depend on. Restricted to `SUPER_ADMIN`. Separately, fish stock
**batches had zero ownership checks** on list/create/update/delete — any
user could view, edit, or delete any other farm's fish stock by ID. Fixed
with the same ownership-check pattern used elsewhere.

**`dashboard.py`** — sensor count, active-alert count, and staff count in
the per-user branch ran the **exact same unscoped, platform-wide query** as
the admin branch — a regular farmer saw total sensor/alert/staff counts
across every farm on the platform, not just their own (aggregate counts
only, not raw records, but still a real scoping bug). Fixed all three to
scope through `FARM_T.USER_ID`. Also fixed the same broken
`SENSOR_AREA_T.POND_ID` join as `reports.py`, which meant `/live-metrics`
always threw and the dashboard's live sensor graphs never had data.

## Still open — please read before considering this "done"

1. **SMTP credentials are not filled in.** Nothing will actually send until
   you add real values to `.env`. Test with a real inbox before demo day.
2. **No real SMS.** OTP goes to email only. If you specifically need SMS,
   that's a paid Twilio/MSG91 account plus a small code change — not
   something any hosting platform provides automatically.
3. **Widespread pattern I did not fix everywhere**: most blueprint
   `except Exception as e:` blocks return `str(e)` directly to the client
   with no `FLASK_ENV` gating — meaning raw database error text (table/column
   names, sometimes query fragments) can leak to any authenticated user when
   something goes wrong, in production too. I fixed this specifically for
   `/login` in round 1. I did not do a sweep across all ~60 endpoints this
   round — that's a real remaining task, mechanical but tedious (wrap each in
   an environment check, log full detail server-side, return generic message
   to client in production).
4. **`accounting.py` has no real financial data source.** Feed cost, harvest
   revenue, and treatment cost are all schema gaps, not code bugs — decide
   with your team whether/how to track these before promising a working P&L
   feature.
5. **`reports.py`'s PDF export is a hardcoded fake stub** — flagged in the
   code, not a security issue, just not a real feature yet.
6. Same audit caveats as round 1 still apply: no dependency vulnerability
   scan run, HTTPS enforcement depends on your hosting setup, and I still
   haven't tested any of this against a live MySQL instance — please
   click through every changed flow yourself before the demo.

---

# Round 2 re-applied — 2026-08-08

The Round 2 changes documented above (mailer.py, app.py login-enumeration
fix, and the staff/settings/accounting/reports/fish/dashboard fixes) had
gone missing from this working copy — only the Round 1 code and this file's
Round 1 section were present. All Round 2 changes listed above have been
re-applied to `backend/` exactly as documented, with `SECURITY FIX` /
`BUG FIX` comments at each change site as before.

## New issue found while re-applying (not in original scope, not fixed)

- **`sensors.py` `GET /alerts`** — queries columns that don't exist on
  `SENSOR_ALERT_T` (`ALERT_TYPE`, `READING_VALUE`, `MESSAGE`, `STATUS`,
  `TRIGGERED_AT`, `RESOLVED_AT` — the real table only has `ALERT_NAME`,
  `MIN_VALUE`, `MAX_VALUE`, `SEVERITY`) and joins `SENSOR_AREA_T` as if it
  had a `POND_ID` column (same wrong-join pattern fixed in `reports.py` and
  `dashboard.py` this round — it doesn't; the real path is
  `SENSOR_REF_T.DEVICE_ID -> DEVICE_T.POND_ID`). This endpoint was not
  mentioned in either round's write-up and was left as-is here to keep this
  a targeted patch — flagging it as a real remaining bug for a follow-up pass.
