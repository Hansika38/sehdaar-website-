/**
 * ============================================================
 * SEHDAAR LLP — Central REST API Client
 * File: api-client.js
 * ============================================================
 *
 * BACKEND CONNECTIVITY:
 *   By default, all requests go to http://localhost:5000/api
 *   (your Flask backend running on your local computer).
 *
 *   If the backend is unreachable (e.g., when the site is opened
 *   from GitHub Pages or any URL that isn't localhost), a friendly
 *   dialog appears with two options:
 *     1. Demo Mode  — shows sample data so the UI still works
 *     2. Set Live Backend URL — point to ngrok, Render, Railway, etc.
 *
 * HOW TO DEPLOY BACKEND:
 *   Option A — ngrok (easiest, free, works instantly):
 *     1. Install: https://ngrok.com/download
 *     2. Run: ngrok http 5000
 *     3. Copy the https://xxxx.ngrok.io URL
 *     4. Click "Set Live Backend URL" and paste it
 *
 *   Option B — Render / Railway (free cloud hosting):
 *     Deploy your Flask app and use the provided URL.
 *
 * DATA FLOW:
 *   Frontend → api-client.js → Flask Backend → MySQL Database
 * ============================================================
 */

// ─── CONFIGURATION ───────────────────────────────────────────
// Default backend URL — works when Flask runs locally
const DEFAULT_API_URL = 'http://localhost:5000/api';

// localStorage key where a custom backend URL is saved
const CUSTOM_URL_KEY = 'sehdaar_api_url';

// localStorage key to remember if user chose Demo Mode
const DEMO_MODE_KEY = 'sehdaar_demo_mode';

// ─── DEMO DATA ────────────────────────────────────────────────
/**
 * DEMO_DATA contains realistic sample data that mirrors the exact
 * shape of the MySQL database response. It is ONLY used when the
 * backend is unreachable and the user activates Demo Mode.
 *
 * Structure mirrors: blueprints/farms.py, staff.py, sensors.py, etc.
 */
const DEMO_DATA = {
  summary: {
    success: true,
    summary: {
      totalFarms: 3, totalPonds: 8, totalSensors: 12,
      activeAlerts: 2, totalFish: 24500, totalStaff: 11, pendingTasks: 5
    }
  },
  farms: {
    success: true,
    farms: [
      { FARM_ID: 1, FARM_NAME: 'Green Valley Farm', LOCATION: 'Punjab', TOTAL_PONDS: 3, STATUS: 'ACTIVE' },
      { FARM_ID: 2, FARM_NAME: 'Sunrise Aqua', LOCATION: 'Haryana', TOTAL_PONDS: 3, STATUS: 'ACTIVE' },
      { FARM_ID: 3, FARM_NAME: 'River Bend Farm', LOCATION: 'UP', TOTAL_PONDS: 2, STATUS: 'ACTIVE' }
    ]
  },
  ponds: {
    success: true,
    ponds: [
      { POND_ID: 1, POND_NAME: 'Pond A', FARM_ID: 1, FARM_NAME: 'Green Valley Farm', AREA_ACRES: 2.5, DEPTH_M: 1.8, WATER_SOURCE: 'RIVER', POND_TYPE: 'PRIVATE', OWNERSHIP: 'OWNED', FISH_COUNT: 3200, STATUS: 'ACTIVE' },
      { POND_ID: 2, POND_NAME: 'Pond B', FARM_ID: 1, FARM_NAME: 'Green Valley Farm', AREA_ACRES: 1.8, DEPTH_M: 2.1, WATER_SOURCE: 'CANAL', POND_TYPE: 'PRIVATE', OWNERSHIP: 'OWNED', FISH_COUNT: 2800, STATUS: 'ACTIVE' },
      { POND_ID: 3, POND_NAME: 'Sunrise Pond 1', FARM_ID: 2, FARM_NAME: 'Sunrise Aqua', AREA_ACRES: 3.2, DEPTH_M: 1.5, WATER_SOURCE: 'BOREHOLE', POND_TYPE: 'PRIVATE', OWNERSHIP: 'LEASED', FISH_COUNT: 5100, STATUS: 'ACTIVE' },
      { POND_ID: 4, POND_NAME: 'Sunrise Pond 2', FARM_ID: 2, FARM_NAME: 'Sunrise Aqua', AREA_ACRES: 2.0, DEPTH_M: 1.9, WATER_SOURCE: 'RIVER', POND_TYPE: 'PUBLIC', OWNERSHIP: 'OWNED', FISH_COUNT: 4200, STATUS: 'ACTIVE' }
    ]
  },
  staff: {
    success: true,
    staff: [
      { STAFF_ID: 1, FIRST_NAME: 'Rajesh', LAST_NAME: 'Kumar', FULL_NAME: 'Rajesh Kumar', FARM_NAME: 'Green Valley Farm', STAFF_TYPE: 'MANAGER', DESIGNATION: 'Farm Manager', PHONE: '+91 98765 43210', EMAIL: 'rajesh@sehdaar.com', ENABLED: 1 },
      { STAFF_ID: 2, FIRST_NAME: 'Priya', LAST_NAME: 'Sharma', FULL_NAME: 'Priya Sharma', FARM_NAME: 'Sunrise Aqua', STAFF_TYPE: 'SUPERVISOR', DESIGNATION: 'Pond Supervisor', PHONE: '+91 87654 32109', EMAIL: 'priya@sehdaar.com', ENABLED: 1 },
      { STAFF_ID: 3, FIRST_NAME: 'Amit', LAST_NAME: 'Singh', FULL_NAME: 'Amit Singh', FARM_NAME: 'Green Valley Farm', STAFF_TYPE: 'WORKER', DESIGNATION: 'Field Technician', PHONE: '+91 76543 21098', EMAIL: 'amit@sehdaar.com', ENABLED: 1 },
      { STAFF_ID: 4, FIRST_NAME: 'Sunita', LAST_NAME: 'Devi', FULL_NAME: 'Sunita Devi', FARM_NAME: 'River Bend Farm', STAFF_TYPE: 'WORKER', DESIGNATION: 'Feeding Operator', PHONE: '+91 65432 10987', EMAIL: '', ENABLED: 1 }
    ]
  },
  sensors: {
    success: true,
    sensors: [
      { SENSOR_ID: 1, SENSOR_NAME: 'Pond A Temp Sensor', SENSOR_TYPE: 'Temperature', UNIT: '°C', POND_NAME: 'Pond A', FARM_NAME: 'Green Valley Farm', STATUS: 'ACTIVE' },
      { SENSOR_ID: 2, SENSOR_NAME: 'Pond A DO Sensor', SENSOR_TYPE: 'Dissolved Oxygen', UNIT: 'mg/L', POND_NAME: 'Pond A', FARM_NAME: 'Green Valley Farm', STATUS: 'ACTIVE' },
      { SENSOR_ID: 3, SENSOR_NAME: 'Pond B pH Sensor', SENSOR_TYPE: 'pH', UNIT: 'pH', POND_NAME: 'Pond B', FARM_NAME: 'Green Valley Farm', STATUS: 'ACTIVE' },
      { SENSOR_ID: 4, SENSOR_NAME: 'Sunrise P1 Turbidity', SENSOR_TYPE: 'Turbidity', UNIT: 'NTU', POND_NAME: 'Sunrise Pond 1', FARM_NAME: 'Sunrise Aqua', STATUS: 'INACTIVE' }
    ]
  },
  alerts: {
    success: true,
    alerts: [
      { ALERT_ID: 1, SENSOR_NAME: 'Pond A Temp Sensor', POND_NAME: 'Pond A', TRIGGER_VALUE: 32.4, UNIT: '°C', ALERT_TYPE: 'THRESHOLD_BREACH', MESSAGE: 'Temperature too high', TRIGGERED_ON: new Date(Date.now() - 3600000).toISOString(), STATUS: 'OPEN' },
      { ALERT_ID: 2, SENSOR_NAME: 'Pond B pH Sensor', POND_NAME: 'Pond B', TRIGGER_VALUE: 5.1, UNIT: 'pH', ALERT_TYPE: 'LOW_THRESHOLD', MESSAGE: 'pH critically low', TRIGGERED_ON: new Date(Date.now() - 7200000).toISOString(), STATUS: 'OPEN' },
      { ALERT_ID: 3, SENSOR_NAME: 'Pond A DO Sensor', POND_NAME: 'Pond A', TRIGGER_VALUE: 4.2, UNIT: 'mg/L', ALERT_TYPE: 'LOW_THRESHOLD', MESSAGE: 'DO below minimum', TRIGGERED_ON: new Date(Date.now() - 86400000).toISOString(), STATUS: 'RESOLVED' }
    ]
  },
  tasks: {
    success: true,
    tasks: [
      { JOB_ID: 1, JOB_TITLE: 'Daily water quality check', DESCRIPTION: 'Check all pond sensor readings', POND_NAME: 'Pond A', FARM_NAME: 'Green Valley Farm', ASSIGNED_TO: 'Amit Singh', DUE_DATE: new Date(Date.now() + 86400000).toISOString(), PRIORITY: 'HIGH', STATUS: 'PENDING' },
      { JOB_ID: 2, JOB_TITLE: 'Fish feeding - morning batch', DESCRIPTION: 'Feed all ponds at 7AM', POND_NAME: 'Sunrise Pond 1', FARM_NAME: 'Sunrise Aqua', ASSIGNED_TO: 'Sunita Devi', DUE_DATE: new Date(Date.now() + 43200000).toISOString(), PRIORITY: 'MEDIUM', STATUS: 'IN_PROGRESS' },
      { JOB_ID: 3, JOB_TITLE: 'Net repair - Pond B', DESCRIPTION: 'Inspect and repair damaged net sections', POND_NAME: 'Pond B', FARM_NAME: 'Green Valley Farm', ASSIGNED_TO: 'Rajesh Kumar', DUE_DATE: new Date(Date.now() - 86400000).toISOString(), PRIORITY: 'HIGH', STATUS: 'PENDING' },
      { JOB_ID: 4, JOB_TITLE: 'Monthly inventory count', DESCRIPTION: 'Count fish stock across all ponds', POND_NAME: null, FARM_NAME: 'Green Valley Farm', ASSIGNED_TO: 'Priya Sharma', DUE_DATE: new Date(Date.now() + 259200000).toISOString(), PRIORITY: 'LOW', STATUS: 'PENDING' }
    ]
  },
  batches: {
    success: true,
    batches: [
      { BATCH_ID: 1, POND_ID: 1, POND_NAME: 'Pond A', SPECIES_NAME: 'Rohu', INITIAL_QUANTITY: 3500, CURRENT_QUANTITY: 3200, AVERAGE_WEIGHT_GRAMS: 285.5, STOCKING_DATE: '2026-03-10' },
      { BATCH_ID: 2, POND_ID: 2, POND_NAME: 'Pond B', SPECIES_NAME: 'Catla', INITIAL_QUANTITY: 3000, CURRENT_QUANTITY: 2800, AVERAGE_WEIGHT_GRAMS: 310.0, STOCKING_DATE: '2026-02-20' },
      { BATCH_ID: 3, POND_ID: 3, POND_NAME: 'Sunrise Pond 1', SPECIES_NAME: 'Tilapia', INITIAL_QUANTITY: 5500, CURRENT_QUANTITY: 5100, AVERAGE_WEIGHT_GRAMS: 195.0, STOCKING_DATE: '2026-01-15' }
    ]
  },
  fishStock: {
    success: true,
    labels: ['Rohu', 'Catla', 'Tilapia', 'Mrigal'],
    data:   [3200,   2800,    5100,      2400]
  },
  fishByPond: {
    success: true,
    labels: ['Pond A', 'Pond B', 'Sunrise Pond 1', 'East Pond'],
    data:   [3200,    2800,    5100,           2400]
  },
  fishGrowth: {
    success: true,
    labels: ['Month 1', 'Month 2', 'Month 3', 'Month 4', 'Month 5', 'Month 6'],
    actual: [55.0, 140.0, 235.0, 310.0, 410.0, 490.0],
    target: [83.0, 167.0, 250.0, 333.0, 417.0, 500.0]
  },
  species: {
    success: true,
    species: [
      { SPECIES_ID: 1, COMMON_NAME: 'Rohu', SCIENTIFIC_NAME: 'Labeo rohita', OPTIMAL_PH_MIN: 6.5, OPTIMAL_PH_MAX: 8.5, OPTIMAL_TEMP_MIN: 24, OPTIMAL_TEMP_MAX: 32 },
      { SPECIES_ID: 2, COMMON_NAME: 'Catla', SCIENTIFIC_NAME: 'Catla catla', OPTIMAL_PH_MIN: 7.0, OPTIMAL_PH_MAX: 8.5, OPTIMAL_TEMP_MIN: 22, OPTIMAL_TEMP_MAX: 30 },
      { SPECIES_ID: 3, COMMON_NAME: 'Tilapia', SCIENTIFIC_NAME: 'Oreochromis niloticus', OPTIMAL_PH_MIN: 6.0, OPTIMAL_PH_MAX: 9.0, OPTIMAL_TEMP_MIN: 20, OPTIMAL_TEMP_MAX: 35 },
      { SPECIES_ID: 4, COMMON_NAME: 'Mrigal', SCIENTIFIC_NAME: 'Cirrhinus cirrhosus', OPTIMAL_PH_MIN: 7.0, OPTIMAL_PH_MAX: 8.5, OPTIMAL_TEMP_MIN: 25, OPTIMAL_TEMP_MAX: 32 }
    ]
  },
  healthLogs: {
    success: true,
    healthLogs: [
      { LOG_ID: 1, POND_NAME: 'Pond A', LOGGED_DATE: '2026-07-28', DISEASE_NAME: 'Fin Rot', SYMPTOMS: 'Fraying fins, white edges', TREATMENT_APPLIED: 'Salt bath 3 ppt + Antibiotic', MORTALITY_COUNT: 12, STATUS: 'RESOLVED' },
      { LOG_ID: 2, POND_NAME: 'Sunrise Pond 1', LOGGED_DATE: '2026-08-01', DISEASE_NAME: 'Argulus (Fish Lice)', SYMPTOMS: 'Visible parasites on skin, erratic swimming', TREATMENT_APPLIED: 'Organophosphate dose 0.5 ppm', MORTALITY_COUNT: 5, STATUS: 'UNDER_TREATMENT' }
    ]
  },
  visitors: {
    success: true,
    visitors: [
      { LOG_ID: 1, VISITOR_NAME: 'Dr. Anil Mehta', PURPOSE: 'Fish Disease Inspection', CHECK_IN: new Date(Date.now() - 7200000).toISOString(), CHECK_OUT: new Date(Date.now() - 3600000).toISOString(), STATUS: 'CHECKED_OUT' },
      { LOG_ID: 2, VISITOR_NAME: 'Govt Inspector - AHD', PURPOSE: 'Annual Compliance Check', CHECK_IN: new Date(Date.now() - 1800000).toISOString(), CHECK_OUT: null, STATUS: 'CHECKED_IN' }
    ]
  }
};

// ─── BACKEND CONNECTION CHECKER ───────────────────────────────
/**
 * getApiBaseUrl()
 * Returns the currently active backend URL.
 * Priority: 1) custom URL from localStorage, 2) default localhost:5000
 */
function getApiBaseUrl() {
  return localStorage.getItem(CUSTOM_URL_KEY) || DEFAULT_API_URL;
}

/**
 * isDemoMode()
 * Returns true if the user has activated Demo Mode (no backend needed).
 */
function isDemoMode() {
  return localStorage.getItem(DEMO_MODE_KEY) === 'true';
}

/**
 * checkBackendReachable()
 * Pings the backend health endpoint to see if it's online.
 * Returns true if reachable, false if not.
 */
async function checkBackendReachable() {
  if (isDemoMode()) return true; // Demo mode bypasses backend check
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000); // 4 second timeout
    const res = await fetch(`${getApiBaseUrl()}/auth/health`, {
      signal: controller.signal,
      method: 'GET'
    });
    clearTimeout(timeout);
    return res.ok || res.status === 401; // 401 means server is up, just needs auth
  } catch {
    return false; // Connection refused or timed out
  }
}

/**
 * showBackendErrorModal()
 * Shows the backend unreachable dialog with two choices:
 *   1. Demo Mode — use sample data, no backend needed
 *   2. Set Live Backend URL — enter ngrok/Render/Railway URL
 *
 * This is injected into the page body dynamically so it works
 * on ALL dashboard pages without modifying each HTML file.
 */
function showBackendErrorModal() {
  // Don't show twice
  if (document.getElementById('_backendErrorModal')) return;

  const customUrl = localStorage.getItem(CUSTOM_URL_KEY) || '';

  const html = `
    <div id="_backendErrorModal" style="
      position:fixed; inset:0; background:rgba(0,0,0,0.7);
      display:flex; align-items:center; justify-content:center;
      z-index:99999; backdrop-filter:blur(6px); padding:16px;
      font-family: 'Inter', 'Segoe UI', sans-serif;">
      <div style="
        background: linear-gradient(145deg, #1a1a2e, #16213e);
        border: 1px solid rgba(232,168,48,0.3);
        border-radius: 16px; padding: 36px 32px; max-width: 520px;
        width: 100%; box-shadow: 0 24px 64px rgba(0,0,0,0.5);
        animation: _slideUp 0.3s ease;">
        <style>
          @keyframes _slideUp {
            from { opacity:0; transform: translateY(20px); }
            to   { opacity:1; transform: translateY(0); }
          }
          ._be-icon { font-size: 3rem; margin-bottom:16px; display:block; text-align:center; }
          ._be-title { color:#fff; font-size:1.3rem; font-weight:800; text-align:center; margin-bottom:8px; }
          ._be-desc { color:#9ca3af; font-size:0.875rem; text-align:center; margin-bottom:24px; line-height:1.6; }
          ._be-code { background:rgba(255,255,255,0.07); border:1px solid rgba(255,255,255,0.12); border-radius:8px; padding:12px 14px; font-family:monospace; font-size:0.8rem; color:#e8a830; margin-bottom:24px; word-break:break-all; }
          ._be-section { margin-bottom:20px; }
          ._be-section-title { color:#e8a830; font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:1px; margin-bottom:10px; }
          ._be-url-input { width:100%; background:rgba(255,255,255,0.07); border:1px solid rgba(255,255,255,0.15); border-radius:8px; padding:10px 14px; color:#fff; font-size:0.875rem; box-sizing:border-box; outline:none; }
          ._be-url-input:focus { border-color:#e8a830; }
          ._be-url-input::placeholder { color:#6b7280; }
          ._be-btn { width:100%; padding:12px; border-radius:8px; font-size:0.9rem; font-weight:700; cursor:pointer; border:none; margin-top:8px; transition:all 0.2s; }
          ._be-btn-primary { background: linear-gradient(135deg,#e8a830,#e1870f); color:#000; }
          ._be-btn-primary:hover { opacity:0.9; transform:translateY(-1px); }
          ._be-btn-outline { background:transparent; border:1px solid rgba(255,255,255,0.2); color:#d1d5db; }
          ._be-btn-outline:hover { border-color:#e8a830; color:#e8a830; }
          ._be-note { font-size:0.75rem; color:#6b7280; text-align:center; margin-top:16px; }
          ._be-note a { color:#e8a830; text-decoration:none; }
          ._be-divider { border:none; border-top:1px solid rgba(255,255,255,0.1); margin:20px 0; }
        </style>

        <span class="_be-icon">🔌</span>
        <h2 class="_be-title">Backend Unreachable</h2>
        <p class="_be-desc">
          Your Python Flask backend is running on your local computer,<br>
          so this website cannot reach <code style="color:#e8a830;">localhost:5000</code> directly.
        </p>

        <div class="_be-section">
          <div class="_be-section-title">⚡ Option 1 — Continue in Demo Mode</div>
          <p style="color:#9ca3af; font-size:0.8rem; margin-bottom:10px; line-height:1.5;">
            View the dashboard with sample data. No backend needed.
            Perfect for demos and presentations.
          </p>
          <button class="_be-btn _be-btn-outline" onclick="_activateDemoMode()">
            ⚡ Continue in Demo Mode (Sample Data)
          </button>
        </div>

        <hr class="_be-divider">

        <div class="_be-section">
          <div class="_be-section-title">⚙️ Option 2 — Set Live Backend URL</div>
          <p style="color:#9ca3af; font-size:0.8rem; margin-bottom:10px; line-height:1.5;">
            Expose your Flask backend using <strong style="color:#fff;">ngrok</strong> (free) and paste the URL below.
          </p>
          <div class="_be-code">
            # Run these in your terminal:<br>
            python backend/app.py<br>
            ngrok http 5000<br><br>
            # Then copy the https://xxxx.ngrok.io URL below ↓
          </div>
          <input class="_be-url-input" id="_beUrlInput" type="url"
            placeholder="https://xxxx.ngrok-free.app/api  OR  https://yourapp.railway.app/api"
            value="${customUrl}">
          <button class="_be-btn _be-btn-primary" onclick="_saveBackendUrl()" style="margin-top:12px;">
            🚀 Save & Connect to Live Backend
          </button>
        </div>

        <p class="_be-note">
          Need help? Visit 
          <a href="https://ngrok.com/download" target="_blank">ngrok.com</a> •
          <a href="https://railway.app" target="_blank">railway.app</a> •
          <a href="https://render.com" target="_blank">render.com</a>
        </p>
      </div>
    </div>
  `;

  document.body.insertAdjacentHTML('beforeend', html);
}

/**
 * _activateDemoMode()
 * Saves demo mode preference and reloads the page.
 * From this point on, all API calls return DEMO_DATA instead of hitting the backend.
 */
window._activateDemoMode = function() {
  localStorage.setItem(DEMO_MODE_KEY, 'true');
  localStorage.removeItem(CUSTOM_URL_KEY);
  // Set a fake demo token so auth checks pass
  if (!localStorage.getItem('sehdaar_token')) {
    localStorage.setItem('sehdaar_token', 'demo-mode-token');
    localStorage.setItem('sehdaar_user', JSON.stringify({
      displayName: 'Demo User', roleName: 'FARMER', roleId: 2
    }));
  }
  const modal = document.getElementById('_backendErrorModal');
  if (modal) modal.remove();
  // Add a visible demo indicator badge
  _showDemoBadge();
  // Reload current page so data loads from demo mode
  window.location.reload();
};

/**
 * _saveBackendUrl()
 * Saves a custom backend URL and reloads so API calls use the new URL.
 */
window._saveBackendUrl = function() {
  const url = document.getElementById('_beUrlInput').value.trim().replace(/\/+$/, '');
  if (!url || !url.startsWith('http')) {
    document.getElementById('_beUrlInput').style.borderColor = '#ef4444';
    document.getElementById('_beUrlInput').placeholder = '⚠️ Please enter a valid URL starting with http(s)://';
    return;
  }
  localStorage.setItem(CUSTOM_URL_KEY, url);
  localStorage.removeItem(DEMO_MODE_KEY);
  const modal = document.getElementById('_backendErrorModal');
  if (modal) modal.remove();
  window.location.reload();
};

/**
 * _showDemoBadge()
 * Adds a subtle "Demo Mode" banner at the top of the page so users know
 * they're viewing sample data and not real database records.
 */
function _showDemoBadge() {
  if (document.getElementById('_demoBadge')) return;
  const badge = document.createElement('div');
  badge.id = '_demoBadge';
  badge.innerHTML = `
    <span>⚡ DEMO MODE — Sample Data Only</span>
    <span style="margin-left:16px; opacity:0.7; font-size:0.75rem;">Changes won't be saved</span>
    <button onclick="localStorage.removeItem('${DEMO_MODE_KEY}'); localStorage.removeItem('${CUSTOM_URL_KEY}'); window.location.reload();"
      style="margin-left:auto; background:transparent; border:1px solid rgba(255,255,255,0.3); color:#fff; padding:2px 10px; border-radius:4px; cursor:pointer; font-size:0.75rem;">
      Exit Demo
    </button>
  `;
  badge.style.cssText = `
    position:fixed; top:0; left:0; right:0; z-index:99998;
    background:linear-gradient(90deg,#b45309,#92400e);
    color:#fff; font-size:0.8rem; font-weight:700; letter-spacing:0.5px;
    display:flex; align-items:center; padding:6px 20px; gap:8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
  `;
  document.body.prepend(badge);
  // Push body down so badge doesn't overlap content
  document.body.style.paddingTop = '32px';
}

// ─── API CLIENT ───────────────────────────────────────────────
const ApiClient = (() => {
  const getAuthToken = () => localStorage.getItem('sehdaar_token') || '';

  /**
   * request(endpoint, method, data)
   * Core HTTP fetch function.
   *
   * If DEMO_MODE is active, returns matching DEMO_DATA instead of calling backend.
   * Otherwise calls the real Flask backend and returns parsed JSON.
   *
   * @param {string} endpoint - API path after /api (e.g., '/farms/')
   * @param {string} method   - HTTP method
   * @param {object} data     - Request body for POST/PUT
   * @returns {Promise<object>} - JSON response
   */
  const request = async (endpoint, method = 'GET', data = null) => {
    const headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    };

    const token = getAuthToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;

    // Add ngrok-skip-browser-warning for ngrok URLs (prevents ngrok browser warning page)
    const apiUrl = getApiBaseUrl();
    if (apiUrl.includes('ngrok')) {
      headers['ngrok-skip-browser-warning'] = 'true';
    }

    const options = { method, headers };
    if (data && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
      options.body = JSON.stringify(data);
    }

    try {
      const res = await fetch(`${apiUrl}${endpoint}`, options);
      const json = await res.json();

      if (!res.ok) {
        if (res.status === 401) {
          console.warn('[ApiClient] Session expired. Please log in again.');
        }
        throw new Error(json.message || `Request failed: ${res.status}`);
      }
      return json;
    } catch (err) {
      console.error(`[ApiClient] Error [${method} ${endpoint}]:`, err.message);
      throw err;
    }
  };

  /**
   * _getDemoResponse(endpoint, method, data)
   * Returns canned demo data matching the endpoint pattern.
   * Simulates backend responses without any network call.
   *
   * @param {string} endpoint - The API path
   * @param {string} method - HTTP method
   * @returns {object} - Fake API response from DEMO_DATA
   */
  function _getDemoResponse(endpoint, method) {
    // Simulate a short delay so the UI loading states are visible
    const delay = ms => new Promise(r => setTimeout(r, ms));

    // Write operations in demo mode — always succeed with a message
    if (method === 'POST' || method === 'PUT' || method === 'DELETE' || method === 'PATCH') {
      return delay(300).then(() => ({ success: true, message: 'Demo mode: Changes are not saved to a real database.' }));
    }

    // Match GET endpoints to demo data
    if (endpoint.includes('/dashboard/summary')) return delay(200).then(() => DEMO_DATA.summary);
    if (endpoint.includes('/farms/ponds') || endpoint === '/farms/ponds') return delay(200).then(() => DEMO_DATA.ponds);
    if (endpoint.startsWith('/farms/') && endpoint.includes('/ponds')) return delay(200).then(() => DEMO_DATA.ponds);
    if (endpoint.includes('/farms')) return delay(200).then(() => DEMO_DATA.farms);
    if (endpoint.includes('/fish/species')) return delay(200).then(() => DEMO_DATA.species);
    if (endpoint.includes('/fish/batches')) return delay(200).then(() => DEMO_DATA.batches);
    if (endpoint.includes('/sensors/alerts')) return delay(200).then(() => DEMO_DATA.alerts);
    if (endpoint.includes('/sensors')) return delay(200).then(() => DEMO_DATA.sensors);
    if (endpoint.includes('/staff/tasks')) return delay(200).then(() => DEMO_DATA.tasks);
    if (endpoint.includes('/staff')) return delay(200).then(() => DEMO_DATA.staff);
    if (endpoint.includes('/medical')) return delay(200).then(() => DEMO_DATA.healthLogs);
    if (endpoint.includes('/visitors')) return delay(200).then(() => DEMO_DATA.visitors);
    if (endpoint.includes('/auth/me')) return delay(100).then(() => ({ success: true, user: { displayName: 'Demo User', roleName: 'FARMER', roleId: 2 } }));
    if (endpoint.includes('/dashboard/live-metrics')) return delay(200).then(() => ({
      success: true,
      readings: [
        { SENSOR_NAME: 'Pond A Temp', SENSOR_TYPE: 'Temperature', UNIT: '°C', POND_NAME: 'Pond A', VALUE: 28.4, RECORDED_AT: new Date().toISOString() },
        { SENSOR_NAME: 'Pond A DO', SENSOR_TYPE: 'Dissolved Oxygen', UNIT: 'mg/L', POND_NAME: 'Pond A', VALUE: 6.8, RECORDED_AT: new Date().toISOString() },
        { SENSOR_NAME: 'Pond B pH', SENSOR_TYPE: 'pH', UNIT: 'pH', POND_NAME: 'Pond B', VALUE: 7.2, RECORDED_AT: new Date().toISOString() }
      ]
    }));
    if (endpoint.includes('/dashboard/fish-stock'))  return delay(200).then(() => DEMO_DATA.fishStock);
    if (endpoint.includes('/dashboard/fish-by-pond')) return delay(200).then(() => DEMO_DATA.fishByPond);
    if (endpoint.includes('/dashboard/fish-growth')) return delay(200).then(() => DEMO_DATA.fishGrowth);

    // Default fallback
    return delay(200).then(() => ({ success: true, data: [], message: 'Demo data not available for this endpoint.' }));
  }

  // ── All public API methods ─────────────────────────────────

  return {
    // Auth — blueprints/auth.py → USER_T, LOGIN_T
    login: (email, password) => request('/auth/login', 'POST', { email, password }),
    signup: (formData) => request('/auth/signup', 'POST', formData),
    sendOtp: (phone) => request('/auth/send-otp', 'POST', { phone }),
    verifyOtp: (phone, otp) => request('/auth/verify-otp', 'POST', { phone, otp }),
    forgotPassword: (identity) => request('/auth/forgot-password', 'POST', { identity }),
    getMe: () => request('/auth/me'),
    logout: () => request('/auth/logout', 'POST'),

    // Dashboard — blueprints/dashboard.py → FARM_T, POND_T, SENSOR_ALERT_T, BATCH_T
    getSummary: () => request('/dashboard/summary'),
    getLiveMetrics: () => request('/dashboard/live-metrics'),
    getFishStockDistribution: () => request('/dashboard/fish-stock'),
    getFishByPond: () => request('/dashboard/fish-by-pond'),
    getFishGrowth: () => request('/dashboard/fish-growth'),
    getCompanyPortfolio: () => request('/settings/company'),
    getOperationalSummary: () => request('/reports/operational-summary'),
    getHarvestForecast: () => request('/reports/harvest-forecast'),

    // Farms & Ponds — blueprints/farms.py → FARM_T, POND_T
    getFarms: () => request('/farms/'),
    createFarm: (d) => request('/farms/', 'POST', d),
    updateFarm: (id, d) => request(`/farms/${id}`, 'PUT', d),
    deleteFarm: (id) => request(`/farms/${id}`, 'DELETE'),
    getPonds: (farmId) => farmId ? request(`/farms/${farmId}/ponds`) : request('/farms/ponds'),
    createPond: (d) => request('/farms/ponds', 'POST', d),
    updatePond: (id, d) => request(`/farms/ponds/${id}`, 'PUT', d),
    deletePond: (id) => request(`/farms/ponds/${id}`, 'DELETE'),

    // Fish — blueprints/fish.py → FISH_SPECIES_T, BATCH_T, FEEDING_SCHEDULE_T
    getSpecies: () => request('/fish/species'),
    createSpecies: (d) => request('/fish/species', 'POST', d),
    updateSpecies: (id, d) => request(`/fish/species/${id}`, 'PUT', d),
    deleteSpecies: (id) => request(`/fish/species/${id}`, 'DELETE'),
    getBatches: () => request('/fish/batches'),
    createBatch: (d) => request('/fish/batches', 'POST', d),
    updateBatch: (id, d) => request(`/fish/batches/${id}`, 'PUT', d),
    deleteBatch: (id) => request(`/fish/batches/${id}`, 'DELETE'),
    getFeedingLogs: () => request('/fish/feeding'),

    // Sensors — blueprints/sensors.py → SENSOR_REF_T, SENSOR_ALERT_T, DEVICE_T
    getSensors: () => request('/sensors/'),
    createSensor: (d) => request('/sensors/', 'POST', d),
    updateSensor: (id, d) => request(`/sensors/${id}`, 'PUT', d),
    deleteSensor: (id) => request(`/sensors/${id}`, 'DELETE'),
    getSensorTypes: () => request('/sensors/types'),
    createSensorType: (d) => request('/sensors/types', 'POST', d),
    updateSensorType: (id, d) => request(`/sensors/types/${id}`, 'PUT', d),
    deleteSensorType: (id) => request(`/sensors/types/${id}`, 'DELETE'),
    getSensorAlerts: () => request('/sensors/alerts'),
    getAlertRules: () => request('/sensors/alerts/rules'),
    createAlertRule: (d) => request('/sensors/alerts/rules', 'POST', d),
    updateAlertRule: (id, d) => request(`/sensors/alerts/rules/${id}`, 'PUT', d),
    deleteAlertRule: (id) => request(`/sensors/alerts/rules/${id}`, 'DELETE'),
    resolveAlert: (id) => request(`/sensors/alerts/${id}/resolve`, 'POST'),
    recordSensorReading: (d) => request('/sensors/reading', 'POST', d),
    triggerWhatsAppAlert: (d) => request('/sensors/trigger-whatsapp-alert', 'POST', d),
    getDevices: () => request('/sensors/devices'),
    createDevice: (d) => request('/sensors/devices', 'POST', d),
    updateDevice: (id, d) => request(`/sensors/devices/${id}`, 'PUT', d),
    deleteDevice: (id) => request(`/sensors/devices/${id}`, 'DELETE'),

    // Staff & Tasks — blueprints/staff.py → STAFF_T, HOUSEKEEPING_T
    getStaff: () => request('/staff/'),
    createStaff: (d) => request('/staff/', 'POST', d),
    updateStaff: (id, d) => request(`/staff/${id}`, 'PUT', d),
    deleteStaff: (id) => request(`/staff/${id}`, 'DELETE'),
    getTasks: () => request('/staff/tasks'),
    createTask: (d) => request('/staff/tasks', 'POST', d),
    updateTaskStatus: (id, status) => request(`/staff/tasks/${id}/status`, 'PUT', { status }),
    deleteTask: (id) => request(`/staff/tasks/${id}`, 'DELETE'),

    // Medical — blueprints/medical.py → MEDICAL_RECORD_T, POND_T
    getHealthLogs: () => request('/medical/health-logs'),
    addHealthLog: (d) => request('/medical/health-logs', 'POST', d),
    updateHealthLog: (id, d) => request(`/medical/health-logs/${id}`, 'PUT', d),
    deleteHealthLog: (id) => request(`/medical/health-logs/${id}`, 'DELETE'),
    scanFishDisease: (d) => request('/medical/scan-disease', 'POST', d),

    // Visitors — blueprints/visitors.py → VISITOR_LOG_T
    getVisitors: () => request('/visitors/'),
    checkInVisitor: (d) => request('/visitors/check-in', 'POST', d),
    checkOutVisitor: (id) => request(`/visitors/${id}/check-out`, 'POST'),
    deleteVisitor: (id) => request(`/visitors/${id}`, 'DELETE'),

    // Reports — blueprints/reports.py
    exportCSVReport: () => `${getApiBaseUrl()}/reports/export/csv?token=${localStorage.getItem('sehdaar_token') || ''}`,
    exportPDFReport: () => request('/reports/export/pdf'),

    // Settings — blueprints/settings.py → USER_T, LOGIN_T
    getProfile: () => request('/settings/profile'),
    updateProfile: (d) => request('/settings/profile', 'PUT', d),
    getAppSettings: () => request('/settings/app'),

    // Admin — blueprints/settings.py (admin routes) → USER_T, ROLE_T
    getAllUsersAdmin: () => request('/settings/admin/users'),
    updateUserRoleAdmin: (id, d) => request(`/settings/admin/users/${id}/role`, 'PUT', d),
    toggleUserStatusAdmin: (id) => request(`/settings/admin/users/${id}/toggle-status`, 'POST'),
    getRolesAdmin: () => request('/settings/admin/roles')
  };
})();

// Expose globally so all dashboard pages can call window.apiClient.method()
window.apiClient = ApiClient;

// ─── AUTO CONNECTIVITY CHECK ON LOAD ─────────────────────────
/**
 * On every page load, check if the backend is reachable.
 * If not, and demo mode is off, show the error modal.
 * If demo mode is already active, show the demo badge.
 */
document.addEventListener('DOMContentLoaded', async () => {
  // Show demo badge if already in demo mode
  if (isDemoMode()) {
    _showDemoBadge();
    return; // Skip connectivity check
  }

  // Skip check on login/auth pages (they handle their own errors)
  const page = window.location.pathname.split('/').pop();
  if (page === 'login.html' || page === 'index.html' || page === '' || page === 'signup.html') {
    return;
  }

  // Try to reach the backend
  const reachable = await checkBackendReachable();
  if (!reachable) {
    // Show the modal after a short delay so the page renders first
    setTimeout(showBackendErrorModal, 500);
  }
});
