/* ===================================================
   FISH FARM DASHBOARD — Shared JavaScript
   Sidebar injection, i18n, table controls, modals
   =================================================== */

// ─── SVG ICONS ───
const ICONS = {
  dashboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
  farms: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 21h18"/><path d="M5 21V7l7-4 7 4v14"/><path d="M9 21v-4h6v4"/></svg>',
  ponds: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12c2-3 6-3 8 0s6 3 8 0"/><path d="M2 17c2-3 6-3 8 0s6 3 8 0"/><ellipse cx="12" cy="7" rx="8" ry="3"/></svg>',
  fish: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6.5 12c3-6 11-6 14 0-3 6-11 6-14 0z"/><circle cx="16" cy="12" r="1"/><path d="M2 12l4.5-3v6L2 12z"/></svg>',
  species: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7h16M4 12h16M4 17h10"/><circle cx="19" cy="17" r="2"/></svg>',
  devices: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="12" rx="2"/><path d="M8 20h8"/><path d="M12 16v4"/></svg>',
  sensors: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>',
  live: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
  alerts: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
  staff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/></svg>',
  tasks: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>',
  medical: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 2v4M16 2v4"/><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M12 10v6M9 13h6"/></svg>',
  visitors: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/><path d="M9 14l2 2 4-4"/></svg>',
  reports: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
  settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z"/></svg>',
  help: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 015.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
  company: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 21h18M4 21V5a2 2 0 012-2h12a2 2 0 012 2v16M9 9h6M9 13h6M9 17h6"/></svg>',
  profile: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
};

// ─── SIDEBAR HTML GENERATOR ───
function getSidebarHTML(activePage) {
  let isSuperAdmin = false;
  try {
    const user = JSON.parse(localStorage.getItem('sehdaar_user') || '{}');
    const rName = user.roleName || user.ROLE_NAME || '';
    const rId = user.roleId || user.ROLE_ID || 2;
    if (rName === 'SUPER_ADMIN' || rId === 1) {
      isSuperAdmin = true;
    }
  } catch(e) {}

  const mainItems = [
    { key: 'dashboard', icon: 'dashboard', label: 'nav.dashboard', text: 'Dashboard', href: 'dashboard.html' }
  ];

  if (isSuperAdmin) {
    mainItems.push({ key: 'company', icon: 'company', label: 'nav.company', text: 'Company Portfolio', href: 'dashboard-company.html' });
  }

  mainItems.push(
    { key: 'farms', icon: 'farms', label: 'nav.farms', text: 'Farms', href: 'dashboard-farms.html' },
    { key: 'ponds', icon: 'ponds', label: 'nav.ponds', text: 'Ponds', href: 'dashboard-ponds.html' }
  );

  const nav = [
    { section: 'nav.section.main', sectionText: 'Main', items: mainItems },
    { section: 'nav.section.monitoring', sectionText: 'Monitoring', items: [
      { key: 'fish', icon: 'fish', label: 'nav.fish', text: 'Fish Stock', href: 'dashboard-fish.html' },
      { key: 'species', icon: 'species', label: 'nav.fish_species', text: 'Fish Species', href: 'dashboard-species.html' },
      { key: 'devices', icon: 'devices', label: 'nav.devices', text: 'IoT Devices', href: 'dashboard-devices.html' },
      { key: 'sensors', icon: 'sensors', label: 'nav.sensors', text: 'Sensors', href: 'dashboard-sensors.html' },
      { key: 'live', icon: 'live', label: 'nav.live_readings', text: 'Live Readings', href: 'dashboard-live.html' },
      { key: 'alerts', icon: 'alerts', label: 'nav.alerts', text: 'Alerts & Incidents', href: 'dashboard-alerts.html' },
    ]},
    { section: 'nav.section.management', sectionText: 'Management', items: [
      { key: 'staff', icon: 'staff', label: 'nav.staff', text: 'Staff Members', href: 'dashboard-staff.html' },
      { key: 'tasks', icon: 'tasks', label: 'nav.tasks', text: 'Jobs & Tasks', href: 'dashboard-tasks.html' },
      { key: 'medical', icon: 'medical', label: 'nav.medical', text: 'Medical Records', href: 'dashboard-medical.html' },
      { key: 'visitors', icon: 'visitors', label: 'nav.visitors', text: 'Visitors & Feedback', href: 'dashboard-visitors.html' },
      { key: 'reports', icon: 'reports', label: 'nav.reports', text: 'Reports', href: 'dashboard-reports.html' },
    ]},
    { section: 'nav.section.system', sectionText: 'System', items: [
      { key: 'profile', icon: 'profile', label: 'nav.my_profile', text: 'My Profile', href: 'dashboard-profile.html' },
      { key: 'settings', icon: 'settings', label: 'nav.settings', text: 'Settings', href: 'dashboard-settings.html' },
    ]}
  ];

  if (isSuperAdmin) {
    nav.find(g => g.section === 'nav.section.system').items.push(
      { key: 'admin-users', icon: 'staff', label: 'nav.admin_users', text: 'User & Role Control', href: 'dashboard-admin-users.html' }
    );
  }

  nav.find(g => g.section === 'nav.section.system').items.push(
    { key: 'help', icon: 'help', label: 'nav.help', text: 'Help Center', href: 'javascript:openHelpModal()' }
  );

  let html = `
    <div class="sidebar-logo">
      <img src="sehdaar-logo.png" alt="Sehdaar Logo" style="height:36px; width:auto; object-fit:contain;">
      <div class="sidebar-logo-text">
        <span class="sidebar-logo-brand" data-i18n="app.name">SEHDAAR LLP</span>
        <span class="sidebar-logo-sub" data-i18n="app.tagline">Fish Farm Management</span>
      </div>
    </div>
    <nav class="sidebar-nav">`;

  nav.forEach(group => {
    html += `<div class="sidebar-section-label" data-i18n="${group.section}">${group.sectionText}</div>`;
    group.items.forEach(item => {
      const cls = item.key === activePage ? 'sidebar-link active' : 'sidebar-link';
      html += `<a href="${item.href}" class="${cls}">
        ${ICONS[item.icon] || ''}
        <span data-i18n="${item.label}">${item.text}</span>
      </a>`;
    });
  });

  html += `</nav>
    <div class="sidebar-footer">
      <select class="sidebar-lang-select" id="langSelect" onchange="i18n.setLang(this.value)">
        <option value="en">English</option>
        <option value="hi">हिन्दी (Hindi)</option>
        <option value="pa">ਪੰਜਾਬੀ (Punjabi)</option>
        <option value="bn">বাংলা (Bengali)</option>
        <option value="te">తెలుగు (Telugu)</option>
        <option value="mr">मराठी (Marathi)</option>
        <option value="ta">தமிழ் (Tamil)</option>
        <option value="ur">اردو (Urdu)</option>
        <option value="gu">ગુજરાતી (Gujarati)</option>
        <option value="kn">ಕನ್ನಡ (Kannada)</option>
        <option value="or">ଓଡ଼ିଆ (Odia)</option>
        <option value="ml">മലയാളം (Malayalam)</option>
        <option value="as">অসমীয়া (Assamese)</option>
        <option value="ks">کٲਸ਼ੁਰ (Kashmiri)</option>
        <option value="kok">कोंकणी (Konkani)</option>
        <option value="sd">سنڌੀ (Sindhi)</option>
        <option value="ne">नेपाली (Nepali)</option>
        <option value="sa">संस्कृतम् (Sanskrit)</option>
        <option value="doi">डोगरी (Dogri)</option>
        <option value="brx">बर' (Bodo)</option>
        <option value="mni">মৈতৈলোন্ (Manipuri)</option>
        <option value="sat">ᱥᱟᱱᱛᱟੜᱤ (Santali)</option>
        <option value="mai">मैथिली (Maithili)</option>
      </select>
      <a href="index.html" class="sidebar-back-link" data-i18n="nav.back_to_site">← Back to Website</a>
    </div>`;

  return html;
}

// ─── HEADER HTML GENERATOR ───
function getHeaderHTML(breadcrumbs) {
  let bcHtml = breadcrumbs.map((bc, i) => {
    if (i < breadcrumbs.length - 1) {
      return `<a href="${bc.href}" data-i18n="${bc.key}">${bc.text}</a><span class="sep"></span>`;
    }
    return `<span data-i18n="${bc.key}">${bc.text}</span>`;
  }).join('');

  let userName = 'User';
  let roleName = 'FARMER';
  let initials = 'U';

  try {
    const user = JSON.parse(localStorage.getItem('sehdaar_user') || '{}');
    userName = user.displayName || user.DISPLAY_NAME || 'User';
    roleName = user.roleName || user.ROLE_NAME || ((user.roleId === 1 || user.ROLE_ID === 1) ? 'SUPER_ADMIN' : 'FARMER');
    const parts = userName.trim().split(' ');
    initials = parts.map(p => p[0]).join('').substring(0, 2).toUpperCase() || 'U';
  } catch (e) {}

  const roleBadgeStyle = roleName === 'SUPER_ADMIN' 
    ? 'background:rgba(0,210,255,0.15); color:#00d2ff; border:1px solid #00d2ff;' 
    : 'background:rgba(0,230,118,0.15); color:#00e676; border:1px solid #00e676;';

  return `
    <div class="dash-header-left">
      <button class="mobile-toggle" onclick="document.querySelector('.dash-sidebar').classList.toggle('open')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
      </button>
      <div class="dash-breadcrumb">${bcHtml}</div>
    </div>
    <div class="dash-header-right">
      <span style="font-size:0.75rem; font-weight:700; padding:3px 8px; border-radius:12px; ${roleBadgeStyle}">${roleName}</span>
      <a href="dashboard-profile.html" style="display:flex; align-items:center; gap:10px; text-decoration:none; color:inherit;" title="View & Edit Profile">
        <span class="header-user-name">${userName}</span>
        <div class="header-avatar" style="cursor:pointer;">${initials}</div>
      </a>
      <a href="#" onclick="performLogout()" class="header-btn" data-i18n="nav.logout">Logout</a>
    </div>`;
}

function performLogout() {
  localStorage.removeItem('sehdaar_token');
  localStorage.removeItem('sehdaar_user');
  window.location.href = 'login.html';
}

// ─── AUTH & PAGE GUARD ───
async function checkPageAuth() {
  const token = localStorage.getItem('sehdaar_token');
  if (!token) {
    window.location.href = 'login.html';
    return false;
  }

  if (window.apiClient && window.apiClient.getMe) {
    try {
      const res = await window.apiClient.getMe();
      if (res && res.success && res.user) {
        localStorage.setItem('sehdaar_user', JSON.stringify(res.user));
        return res.user;
      }
    } catch(err) {
      console.warn('Authentication token check failed:', err.message);
    }
  }
  return true;
}

// ─── INITIALIZE DASHBOARD PAGE ───
async function initDashboard(activePage, breadcrumbs) {
  await checkPageAuth();

  const sidebarEl = document.getElementById('dash-sidebar');
  if (sidebarEl) {
    sidebarEl.innerHTML = getSidebarHTML(activePage);
  }

  const headerEl = document.getElementById('dash-header');
  if (headerEl) {
    headerEl.innerHTML = getHeaderHTML(breadcrumbs);
  }

  if (typeof i18n !== 'undefined') {
    i18n.init();
    const sel = document.getElementById('langSelect');
    if (sel) sel.value = i18n.currentLang;
  }

  // Ensure globalHelpModal is present on every page
  ensureHelpModal();
}

// ─── HELP MODAL HANDLER ───
function ensureHelpModal() {
  if (!document.getElementById('globalHelpModal')) {
    const helpModalHTML = `
      <div class="modal-overlay" id="globalHelpModal">
        <div class="modal" style="max-width: 600px;">
          <div class="modal-header">
            <h3 class="modal-title" data-i18n="help.title">Support & Help Center</h3>
            <button class="modal-close" onclick="closeModal('globalHelpModal')">&times;</button>
          </div>
          <div class="modal-body" style="max-height: 70vh; overflow-y: auto;">
            <div style="margin-bottom: 20px; border-bottom: 1px solid var(--border); padding-bottom: 12px;">
              <h4 style="color:var(--accent); font-weight:700; margin-bottom: 8px;" data-i18n="help.faq_title">Frequently Asked Questions</h4>
              <p style="margin-bottom:8px; font-size:0.85rem;"><strong>Q: How do I change the dashboard language?</strong><br>A: Click the language dropdown selector in the top-right corner of the dashboard header.</p>
              <p style="margin-bottom:8px; font-size:0.85rem;"><strong>Q: Why is a sensor status showing offline/inactive?</strong><br>A: Verify the physical battery connection on the sensor node or check the signal strength of the local gateway.</p>
              <p style="margin-bottom:8px; font-size:0.85rem;"><strong>Q: How do I export my pond growth records?</strong><br>A: Navigate to the Reports page and click the "Export CSV" button at the top-right.</p>
              <p style="margin-bottom:8px; font-size:0.85rem;"><strong>Q: How do I set telemetry reading intervals?</strong><br>A: Telemetry reading interval defaults to 30 minutes under Devices & Settings.</p>
            </div>
            <div>
              <h4 style="color:var(--accent); font-weight:700; margin-bottom: 8px;" data-i18n="help.contact_support">Contact Technical Support</h4>
              <p style="font-size:0.85rem; margin-bottom: 4px;"><strong>Support Manager:</strong> Arjun Mohil</p>
              <p style="font-size:0.85rem; margin-bottom: 4px;"><strong>Email:</strong> arjunmohil@gmail.com / sehdaar@gmail.com</p>
              <p style="font-size:0.85rem; margin-bottom: 4px;"><strong>Phone:</strong> +91 85274 28985</p>
              <p style="font-size:0.85rem; margin-bottom: 4px;"><strong>Company Address:</strong> SEHDAAR LLP Fish Farm Head Office, India</p>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" onclick="closeModal('globalHelpModal')" data-i18n="btn.close">Close</button>
          </div>
        </div>
      </div>
    `;
    const tempDiv = document.createElement('div');
    tempDiv.innerHTML = helpModalHTML;
    document.body.appendChild(tempDiv.firstElementChild);
  }
}

function openHelpModal() {
  ensureHelpModal();
  openModal('globalHelpModal');
}

function closeHelpModal() {
  closeModal('globalHelpModal');
}

// Close Help Modal on backdrop click
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) {
    e.target.classList.remove('show', 'open');
  }
});

function openModal(id) {
  const modal = document.getElementById(id);
  if (modal) modal.classList.add('show', 'open');
}

function closeModal(id) {
  const modal = document.getElementById(id);
  if (modal) modal.classList.remove('show', 'open');
}

function switchTab(tabGroup, tabName) {
  document.querySelectorAll(`[data-tab-group="${tabGroup}"] .tab`).forEach(t => t.classList.remove('active'));
  document.querySelectorAll(`[data-tab-content="${tabGroup}"]`).forEach(c => c.classList.remove('active'));
  
  document.querySelector(`[data-tab-group="${tabGroup}"] .tab[data-tab="${tabName}"]`)?.classList.add('active');
  document.getElementById(`tab-${tabName}`)?.classList.add('active');
}

function filterTable(inputId, tableId) {
  const filter = document.getElementById(inputId).value.toLowerCase();
  const rows = document.querySelectorAll(`#${tableId} tbody tr`);
  rows.forEach(row => {
    const text = row.textContent.toLowerCase();
    row.style.display = text.includes(filter) ? '' : 'none';
  });
}

// ─── COMPACT SVG CHART RENDERERS WITH EXPLICIT AXIS LABELS ───
function renderLineChart(containerId, series, labels, options = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;
  
  const width = options.width || 480;
  const height = options.height || 160; // Compact height
  const paddingLeft = options.yLabel ? 50 : 35;
  const paddingRight = 15;
  const paddingTop = 20;
  const paddingBottom = options.xLabel ? 38 : 25;
  
  const plotWidth = width - paddingLeft - paddingRight;
  const plotHeight = height - paddingTop - paddingBottom;
  
  let maxVal = 0.1;
  series.forEach(s => {
    const sMax = Math.max(...s.data);
    if (sMax > maxVal) maxVal = sMax;
  });
  maxVal = Math.ceil(maxVal * 1.1);
  
  let svg = `<svg viewBox="0 0 ${width} ${height}" style="width:100%; height:100%; max-height:160px; overflow:visible; font-family:inherit;">`;
  
  svg += `<defs>`;
  series.forEach((s, idx) => {
    const color = s.color || '#E8A830';
    svg += `
      <linearGradient id="area-grad-${containerId}-${idx}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${color}" stop-opacity="0.3" />
        <stop offset="100%" stop-color="${color}" stop-opacity="0.0" />
      </linearGradient>
    `;
  });
  svg += `</defs>`;
  
  const steps = 4;
  for (let i = 0; i <= steps; i++) {
    const yVal = (maxVal / steps) * i;
    const yPos = height - paddingBottom - (plotHeight / steps) * i;
    svg += `<line x1="${paddingLeft}" y1="${yPos}" x2="${width - paddingRight}" y2="${yPos}" stroke="var(--border)" stroke-width="1" stroke-dasharray="2,2" opacity="0.5" />`;
    svg += `<text x="${paddingLeft - 6}" y="${yPos + 3}" fill="var(--text-secondary)" font-size="8.5" text-anchor="end">${yVal.toFixed(0)}</text>`;
  }
  
  const totalPoints = labels.length;
  const colWidth = plotWidth / (totalPoints - 1 || 1);
  labels.forEach((lbl, idx) => {
    const xPos = paddingLeft + colWidth * idx;
    svg += `<text x="${xPos}" y="${height - paddingBottom + 14}" fill="var(--text-secondary)" font-size="8.5" text-anchor="middle">${lbl}</text>`;
  });
  
  series.forEach((s, sIdx) => {
    const color = s.color || '#E8A830';
    let points = [];
    s.data.forEach((val, idx) => {
      const x = paddingLeft + colWidth * idx;
      const y = height - paddingBottom - (val / maxVal) * plotHeight;
      points.push({ x, y });
    });
    
    if (points.length > 0) {
      let areaPath = `M ${points[0].x} ${height - paddingBottom} `;
      points.forEach(p => {
        areaPath += `L ${p.x} ${p.y} `;
      });
      areaPath += `L ${points[points.length - 1].x} ${height - paddingBottom} Z`;
      svg += `<path d="${areaPath}" fill="url(#area-grad-${containerId}-${sIdx})" />`;
    }
    
    if (points.length > 0) {
      let linePath = `M ${points[0].x} ${points[0].y} `;
      for (let i = 1; i < points.length; i++) {
        linePath += `L ${points[i].x} ${points[i].y} `;
      }
      svg += `<path d="${linePath}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />`;
    }
    
    points.forEach((p, idx) => {
      const yOffset = sIdx === 0 ? p.y - 6 : p.y + 12;
      svg += `
        <circle cx="${p.x}" cy="${p.y}" r="3.5" fill="#ffffff" stroke="${color}" stroke-width="1.5">
          <title>${s.name}: ${s.data[idx]}</title>
        </circle>
        <text x="${p.x}" y="${yOffset}" fill="${color}" font-size="8" font-weight="700" text-anchor="middle">${s.data[idx]}</text>
      `;
    });
  });
  
  let legendX = paddingLeft;
  series.forEach((s) => {
    const color = s.color || '#E8A830';
    svg += `
      <rect x="${legendX}" y="2" width="8" height="4" rx="1" fill="${color}" />
      <text x="${legendX + 12}" y="6" fill="var(--text-primary)" font-size="8" font-weight="600">${s.name}</text>
    `;
    legendX += 110;
  });
  
  if (options.yLabel) {
    svg += `
      <text x="-${(paddingTop + plotHeight / 2)}" y="10" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" transform="rotate(-90)" letter-spacing="0.5">
        ${options.yLabel.toUpperCase()}
      </text>
    `;
  }

  if (options.xLabel) {
    svg += `
      <text x="${paddingLeft + plotWidth / 2}" y="${height - 2}" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" letter-spacing="0.5">
        ${options.xLabel.toUpperCase()}
      </text>
    `;
  }
  
  svg += `</svg>`;
  container.innerHTML = svg;
}

function renderBarChart(containerId, data, labels, options = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;
  
  const width = options.width || 480;
  const height = options.height || 160; // Compact height
  const paddingLeft = options.yLabel ? 50 : 35;
  const paddingRight = 15;
  const paddingTop = 20;
  const paddingBottom = options.xLabel ? 38 : 25;
  
  const plotWidth = width - paddingLeft - paddingRight;
  const plotHeight = height - paddingTop - paddingBottom;
  
  const maxVal = Math.ceil(Math.max(...data) * 1.1) || 10;
  const color = options.color || '#E1870F';
  
  let svg = `<svg viewBox="0 0 ${width} ${height}" style="width:100%; height:100%; max-height:160px; overflow:visible; font-family:inherit;">`;
  
  const steps = 4;
  for (let i = 0; i <= steps; i++) {
    const yVal = (maxVal / steps) * i;
    const yPos = height - paddingBottom - (plotHeight / steps) * i;
    svg += `<line x1="${paddingLeft}" y1="${yPos}" x2="${width - paddingRight}" y2="${yPos}" stroke="var(--border)" stroke-width="1" stroke-dasharray="2,2" opacity="0.5" />`;
    svg += `<text x="${paddingLeft - 6}" y="${yPos + 3}" fill="var(--text-secondary)" font-size="8.5" text-anchor="end">${yVal.toFixed(0)}</text>`;
  }
  
  const totalBars = data.length;
  const gapRatio = 0.35;
  const totalColWidth = plotWidth / totalBars;
  const barWidth = totalColWidth * (1 - gapRatio);
  
  data.forEach((val, idx) => {
    const xPos = paddingLeft + totalColWidth * idx + (totalColWidth * gapRatio) / 2;
    const barHeight = (val / maxVal) * plotHeight;
    const yPos = height - paddingBottom - barHeight;
    
    svg += `
      <g>
        <rect x="${xPos}" y="${yPos}" width="${barWidth}" height="${barHeight}" rx="2" fill="${color}" opacity="0.85">
          <title>${val}</title>
        </rect>
        <text x="${xPos + barWidth / 2}" y="${yPos - 4}" fill="var(--text-primary)" font-size="8.5" font-weight="700" text-anchor="middle">${val}</text>
      </g>
    `;
    
    svg += `<text x="${xPos + barWidth / 2}" y="${height - paddingBottom + 14}" fill="var(--text-secondary)" font-size="8.5" text-anchor="middle">${labels[idx]}</text>`;
  });
  
  if (options.yLabel) {
    svg += `
      <text x="-${(paddingTop + plotHeight / 2)}" y="10" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" transform="rotate(-90)" letter-spacing="0.5">
        ${options.yLabel.toUpperCase()}
      </text>
    `;
  }

  if (options.xLabel) {
    svg += `
      <text x="${paddingLeft + plotWidth / 2}" y="${height - 2}" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" letter-spacing="0.5">
        ${options.xLabel.toUpperCase()}
      </text>
    `;
  }
  
  svg += `</svg>`;
  container.innerHTML = svg;
}

function renderDoughnutChart(containerId, data, labels, colors) {
  const container = document.getElementById(containerId);
  if (!container) return;
  
  const total = data.reduce((sum, val) => sum + val, 0);
  const size = 160;
  const radius = 50;
  const circumference = 2 * Math.PI * radius;
  const center = size / 2;
  
  let svg = `<svg viewBox="0 0 ${size + 140} ${size}" style="width:100%; height:100%; max-height:160px; overflow:visible; font-family:inherit;">`;
  
  let accumulatedPercent = 0;
  
  data.forEach((val, idx) => {
    const percent = val / total;
    const dashArray = `${percent * circumference} ${circumference}`;
    const dashOffset = -accumulatedPercent * circumference;
    const color = colors[idx % colors.length];
    
    svg += `
      <circle cx="${center}" cy="${center}" r="${radius}" 
              fill="none" 
              stroke="${color}" 
              stroke-width="16" 
              stroke-dasharray="${dashArray}" 
              stroke-dashoffset="${dashOffset}" 
              transform="rotate(-90 ${center} ${center})">
        <title>${labels[idx]}: ${val} (${(percent * 100).toFixed(1)}%)</title>
      </circle>
    `;
    
    accumulatedPercent += percent;
  });
  
  svg += `
    <text x="${center}" y="${center - 4}" text-anchor="middle" font-size="8" fill="var(--text-secondary)" font-weight="600">TOTAL STOCK</text>
    <text x="${center}" y="${center + 12}" text-anchor="middle" font-size="13" fill="var(--text-primary)" font-weight="800">${total.toLocaleString()}</text>
  `;
  
  let legendY = center - (labels.length * 16) / 2 + 4;
  labels.forEach((lbl, idx) => {
    const color = colors[idx % colors.length];
    const val = data[idx];
    const pct = ((val / total) * 100).toFixed(1);
    svg += `
      <g>
        <rect x="${size + 10}" y="${legendY}" width="8" height="8" rx="2" fill="${color}" />
        <text x="${size + 22}" y="${legendY + 7}" fill="var(--text-primary)" font-size="8.5" font-weight="700">${lbl}</text>
        <text x="${size + 130}" y="${legendY + 7}" fill="var(--text-secondary)" font-size="8.5" text-anchor="end">${val.toLocaleString()} (${pct}%)</text>
      </g>
    `;
    legendY += 16;
  });
  
  svg += `</svg>`;
  container.innerHTML = svg;
}

function renderGroupedBarChart(containerId, datasets, labels, options = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const width = options.width || 480;
  const height = options.height || 160; // Compact height
  const paddingLeft = options.yLabel ? 50 : 35;
  const paddingRight = 15;
  const paddingTop = 22;
  const paddingBottom = options.xLabel ? 38 : 25;

  const plotWidth = width - paddingLeft - paddingRight;
  const plotHeight = height - paddingTop - paddingBottom;

  let maxVal = 0.1;
  datasets.forEach(ds => {
    const dsMax = Math.max(...ds.data);
    if (dsMax > maxVal) maxVal = dsMax;
  });
  maxVal = Math.ceil(maxVal * 1.1);

  let svg = `<svg viewBox="0 0 ${width} ${height}" style="width:100%; height:100%; max-height:160px; overflow:visible; font-family:inherit;">`;

  const steps = 4;
  for (let i = 0; i <= steps; i++) {
    const yVal = (maxVal / steps) * i;
    const yPos = height - paddingBottom - (plotHeight / steps) * i;
    svg += `<line x1="${paddingLeft}" y1="${yPos}" x2="${width - paddingRight}" y2="${yPos}" stroke="var(--border)" stroke-width="1" stroke-dasharray="2,2" opacity="0.5" />`;
    svg += `<text x="${paddingLeft - 6}" y="${yPos + 3}" fill="var(--text-secondary)" font-size="8.5" text-anchor="end">${yVal.toFixed(0)}</text>`;
  }

  const groupCount = labels.length;
  const groupWidth = plotWidth / groupCount;
  const datasetCount = datasets.length;
  const barWidth = (groupWidth * 0.7) / datasetCount;

  labels.forEach((lbl, gIdx) => {
    const groupStartX = paddingLeft + groupWidth * gIdx + (groupWidth * 0.15);

    datasets.forEach((ds, dIdx) => {
      const val = ds.data[gIdx];
      const barHeight = (val / maxVal) * plotHeight;
      const xPos = groupStartX + dIdx * barWidth;
      const yPos = height - paddingBottom - barHeight;
      const color = ds.color || '#E8A830';

      svg += `
        <g>
          <rect x="${xPos}" y="${yPos}" width="${barWidth - 2}" height="${barHeight}" rx="2" fill="${color}">
            <title>${ds.name} (${lbl}): ${val}</title>
          </rect>
        </g>
      `;
    });

    const groupCenterX = paddingLeft + groupWidth * gIdx + groupWidth / 2;
    svg += `<text x="${groupCenterX}" y="${height - paddingBottom + 14}" fill="var(--text-secondary)" font-size="8.5" text-anchor="middle">${lbl}</text>`;
  });

  let legendX = paddingLeft;
  datasets.forEach((ds) => {
    const color = ds.color || '#E8A830';
    svg += `
      <rect x="${legendX}" y="2" width="8" height="4" rx="1" fill="${color}" />
      <text x="${legendX + 12}" y="6" fill="var(--text-primary)" font-size="8" font-weight="600">${ds.name}</text>
    `;
    legendX += 110;
  });

  if (options.yLabel) {
    svg += `
      <text x="-${(paddingTop + plotHeight / 2)}" y="10" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" transform="rotate(-90)" letter-spacing="0.5">
        ${options.yLabel.toUpperCase()}
      </text>
    `;
  }

  if (options.xLabel) {
    svg += `
      <text x="${paddingLeft + plotWidth / 2}" y="${height - 2}" 
            fill="var(--text-secondary)" font-size="8" font-weight="700" 
            text-anchor="middle" letter-spacing="0.5">
        ${options.xLabel.toUpperCase()}
      </text>
    `;
  }

  svg += `</svg>`;
  container.innerHTML = svg;
}
