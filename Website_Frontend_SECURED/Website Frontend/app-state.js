/**
 * ============================================================
 * SEHDAAR LLP — Application State Manager (Legacy Shim)
 * File: app-state.js
 * ============================================================
 *
 * PURPOSE:
 *   This file previously stored all application data in the
 *   browser's localStorage as a mock database. That approach
 *   has been REPLACED by real backend API calls (api-client.js).
 *
 * CURRENT ROLE:
 *   This file is kept only for backward compatibility. It no
 *   longer contains any hardcoded default data. All data now
 *   comes directly from the MySQL database via the Flask backend.
 *
 * DATA FLOW (How data actually works now):
 *   Browser HTML Page
 *     → api-client.js    (makes HTTP fetch() calls)
 *     → Flask Backend    (Python, runs on localhost:5000)
 *     → MySQL Database   (FARM_T, POND_T, STAFF_T, etc.)
 *
 * IF YOU NEED CRUD DATA: Use window.apiClient methods instead.
 *   Example: const res = await window.apiClient.getFarms();
 *
 * IMPORTANT: Do NOT add hardcoded data back here.
 *   Any data added here will OVERRIDE the database and cause
 *   incorrect information to be displayed to users.
 * ============================================================
 */

const AppState = (() => {
  /**
   * resetToDefaults() - No-op stub kept for compatibility.
   * Previously reset all localStorage data to hardcoded defaults.
   * Now simply logs a notice since all data comes from the database.
   */
  const resetToDefaults = () => {
    console.info('[AppState] resetToDefaults() called — data now comes from MySQL database via backend API. No localStorage reset needed.');
    location.reload();
  };

  // Return public API — all CRUD is now handled by api-client.js
  return {
    resetToDefaults
  };
})();

// Export global to window scope for backward compatibility
window.appState = AppState;
