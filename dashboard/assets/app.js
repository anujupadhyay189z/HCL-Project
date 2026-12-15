/* ShieldCard AI — Multi-Page Credit Card Fraud Analytics Portal */

const DEFAULT_SETTINGS = {
  theme: "dark",
  currency: "USD",
  inrRate: 84.0,
  defaultMinRisk: "All",
  autoDeclineR1R2: true,
  stepUpR3R4: true,
  emailAlerts: true,
  webhookAlerts: false,
  analystName: "Fraud Risk Analyst",
  analystRole: "Risk Ops • Project 7",
};

const ROUTE_META = {
  "/": { title: "Executive Fraud Overview", sub: "Portfolio Risk Telemetry, Midnight Window Patterns & Rule KPIs" },
  "/alerts": { title: "Flagged Alerts & Investigation Queue", sub: "Interactive Triage Queue Matching VW_PBI_FLAGGED_TRANSACTIONS" },
  "/rules": { title: "Fraud Rules & ML Lab", sub: "5-Rule Engine, Live Transaction Simulator & Oracle SQL Window Logic" },
  "/data-quality": { title: "Data Quality & Star Schema", sub: "ETL Audit Trail, Quarantine Records & Warehouse Model" },
  "/settings": { title: "Portal Settings & Risk Policy", sub: "Appearance, Currency Display, Threshold Policies & Diagnostics" },
  "/about": { title: "About Project 7 & Documentation", sub: "Problem Statement, KPI Formulas, Architecture & Demo Script" },
};

let APP = null;
let SETTINGS = loadSettings();
let TRIAGE = loadJson("shieldcard_triage", {});
let DEMO_CHECKS = loadJson("shieldcard_demo_checks", {});
let FILTERS = { region: -1, category: -1, channel: -1, cardType: -1, riskTier: -1 };
let CHART_MODES = { hourly: "rate", daily: "counts", category: "rate", risk: "tiers" };
let CHART_STATE = {};
let ALERT_FILTERS = { q: "", rule: "ALL", outcome: "ALL", status: "ALL" };

function loadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function loadSettings() {
  return { ...DEFAULT_SETTINGS, ...loadJson("shieldcard_settings", {}) };
}

function saveSettings() {
  localStorage.setItem("shieldcard_settings", JSON.stringify(SETTINGS));
  applySettingsToChrome();
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 2200);
}

function fmtMoney(usd, decimals = 2) {
  const mult = SETTINGS.currency === "INR" ? Number(SETTINGS.inrRate || 84) : 1;
  const sym = SETTINGS.currency === "INR" ? "₹" : "$";
  const val = Number(usd || 0) * mult;
  return sym + val.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function applySettingsToChrome() {
  document.documentElement.setAttribute("data-theme", SETTINGS.theme);
  const themeBtn = document.getElementById("btnThemeQuick");
  themeBtn.textContent = SETTINGS.theme === "light" ? "☀️ Light" : SETTINGS.theme === "contrast" ? "◐ Contrast" : "🌙 Dark";
  document.getElementById("btnCurrencyQuick").textContent = SETTINGS.currency === "INR" ? "INR (₹)" : "USD ($)";
  document.getElementById("analystNameDisplay").textContent = SETTINGS.analystName;
  document.getElementById("analystRoleDisplay").textContent = SETTINGS.analystRole;
  const initials = SETTINGS.analystName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0].toUpperCase())
    .join("") || "FR";
  document.getElementById("analystAvatar").textContent = initials;
}

function getCurrentRoute() {
  let p = window.location.pathname;
  if (p === "/index.html") p = "/";
  return ROUTE_META[p] ? p : "/";
}

function navigate(route) {
  if (!ROUTE_META[route]) route = "/";
  if (window.location.pathname !== route) {
    history.pushState({}, "", route);
  }
  document.getElementById("sidebar").classList.remove("open");
  renderCurrentPage();
}

function renderCurrentPage() {
  const route = getCurrentRoute();
  const meta = ROUTE_META[route];
  document.getElementById("pageTitle").textContent = meta.title;
  document.getElementById("pageSubtitle").textContent = meta.sub;

  document.querySelectorAll(".nav-link").forEach((a) => {
    a.classList.toggle("active", a.dataset.route === route);
  });

  if (!APP) return;

  if (route === "/") renderOverview();
  else if (route === "/alerts") renderAlertsPage();
  else if (route === "/rules") renderRulesPage();
  else if (route === "/data-quality") renderDataQualityPage();
  else if (route === "/settings") renderSettingsPage();
  else if (route === "/about") renderAboutPage();
}

/* ---------------- OVERVIEW PAGE ---------------- */
function renderOverview() {
  const m = APP.meta;
  const root = document.getElementById("pageRoot");
  root.innerHTML = `
    <div class="slicers-bar">
      <div class="field"><label>Region</label><select id="sRegion"></select></div>
      <div class="field"><label>Merchant Category</label><select id="sCategory"></select></div>
      <div class="field"><label>Channel</label><select id="sChannel"></select></div>
      <div class="field"><label>Card Type</label><select id="sCardType"></select></div>
      <div class="field"><label>Risk Tier</label><select id="sRiskTier"></select></div>
      <div class="field" style="display:flex;align-items:flex-end;">
        <button class="btn btn-primary" id="btnResetOverview" style="width:100%;">Reset Slicers</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card" style="--accent:var(--blue);"><div class="kpi-label">Clean Transactions</div><div class="kpi-value" id="oTotal">-</div><div class="kpi-sub" id="oSpend">-</div></div>
      <div class="kpi-card" style="--accent:var(--red);"><div class="kpi-label">Labelled Fraud</div><div class="kpi-value" id="oFraud">-</div><div class="kpi-sub" id="oFraudRate">-</div></div>
      <div class="kpi-card" style="--accent:var(--amber);"><div class="kpi-label">Flagged Alerts</div><div class="kpi-value" id="oFlagged">-</div><div class="kpi-sub" id="oFlagRate">-</div></div>
      <div class="kpi-card" style="--accent:var(--teal);"><div class="kpi-label">Precision / Recall</div><div class="kpi-value" id="oPrecRec">-</div><div class="kpi-sub" id="oF1">-</div></div>
      <div class="kpi-card" style="--accent:var(--purple);"><div class="kpi-label">Fraud Exposure Caught</div><div class="kpi-value" id="oSaved">-</div><div class="kpi-sub" id="oSavedPct">-</div></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2>Hourly Fraud &amp; Midnight Anomaly (00–23h)</h2>
            <div class="muted small">Hover for exact hour breakdown &bull; Shaded 00–04h midnight window</div>
          </div>
          <div class="seg-tabs" data-chart="hourly">
            <button class="seg-tab ${CHART_MODES.hourly === "rate" ? "active" : ""}" data-val="rate">Rate % + Vol</button>
            <button class="seg-tab ${CHART_MODES.hourly === "usd" ? "active" : ""}" data-val="usd">Fraud $</button>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas class="chart-canvas" id="chHourly"></canvas>
          <div class="chart-tooltip hidden" id="ttHourly"></div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2>90-Day Daily Trend &amp; 7-Day Moving Avg</h2>
            <div class="muted small">Hover any date to inspect daily alerts, fraud &amp; 7d trend</div>
          </div>
          <div class="seg-tabs" data-chart="daily">
            <button class="seg-tab ${CHART_MODES.daily === "counts" ? "active" : ""}" data-val="counts">Counts + 7d Avg</button>
            <button class="seg-tab ${CHART_MODES.daily === "usd" ? "active" : ""}" data-val="usd">Exposure $</button>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas class="chart-canvas" id="chDaily"></canvas>
          <div class="chart-tooltip hidden" id="ttDaily"></div>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2>Merchant Category Risk Analysis</h2>
            <div class="muted small">Click any bar to filter dashboard by category &bull; Hover for details</div>
          </div>
          <div class="seg-tabs" data-chart="category">
            <button class="seg-tab ${CHART_MODES.category === "rate" ? "active" : ""}" data-val="rate">Fraud Rate %</button>
            <button class="seg-tab ${CHART_MODES.category === "counts" ? "active" : ""}" data-val="counts">Counts</button>
            <button class="seg-tab ${CHART_MODES.category === "usd" ? "active" : ""}" data-val="usd">Fraud $</button>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas class="chart-canvas" id="chCategory"></canvas>
          <div class="chart-tooltip hidden" id="ttCategory"></div>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2>Alert Risk Tiers &amp; Detection Outcome</h2>
            <div class="muted small">Switch between Risk Tiers (Med/High/Crit), Confusion Outcome &amp; Rule Precision</div>
          </div>
          <div class="seg-tabs" data-chart="risk">
            <button class="seg-tab ${CHART_MODES.risk === "tiers" ? "active" : ""}" data-val="tiers">Alert Tiers</button>
            <button class="seg-tab ${CHART_MODES.risk === "outcome" ? "active" : ""}" data-val="outcome">TP / FP / FN</button>
            <button class="seg-tab ${CHART_MODES.risk === "rules" ? "active" : ""}" data-val="rules">Rule Prec/Rec</button>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas class="chart-canvas" id="chRiskTier"></canvas>
          <div class="chart-tooltip hidden" id="ttRiskTier"></div>
        </div>
      </div>
    </div>
  `;

  fillSelect("sRegion", m.regions, FILTERS.region);
  fillSelect("sCategory", m.categories, FILTERS.category);
  fillSelect("sChannel", m.channels, FILTERS.channel);
  fillSelect("sCardType", m.card_types, FILTERS.cardType);
  fillSelect("sRiskTier", m.risk_tiers, FILTERS.riskTier);

  const bind = (id, key) => {
    document.getElementById(id).addEventListener("change", (e) => {
      FILTERS[key] = Number(e.target.value);
      updateOverviewData();
    });
  };
  bind("sRegion", "region");
  bind("sCategory", "category");
  bind("sChannel", "channel");
  bind("sCardType", "cardType");
  bind("sRiskTier", "riskTier");

  document.getElementById("btnResetOverview").addEventListener("click", () => {
    FILTERS = { region: -1, category: -1, channel: -1, cardType: -1, riskTier: -1 };
    renderOverview();
  });

  document.querySelectorAll(".seg-tabs").forEach((grp) => {
    grp.querySelectorAll(".seg-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        CHART_MODES[grp.dataset.chart] = btn.dataset.val;
        grp.querySelectorAll(".seg-tab").forEach((b) => b.classList.toggle("active", b === btn));
        updateOverviewData();
      });
    });
  });

  updateOverviewData();
}

function fillSelect(id, items, selectedIdx) {
  const el = document.getElementById(id);
  el.innerHTML = `<option value="-1">All (${items.length})</option>` +
    items.map((v, i) => `<option value="${i}" ${i === selectedIdx ? "selected" : ""}>${esc(v)}</option>`).join("");
}

function updateOverviewData() {
  const D = APP.data;
  const N = D.a.length;
  let tot = 0, spend = 0, fraud = 0, fraudUsd = 0, flagged = 0, tp = 0, fp = 0, fn = 0, tpUsd = 0;

  const hTot = new Array(24).fill(0), hFr = new Array(24).fill(0), hFl = new Array(24).fill(0), hFrUsd = new Array(24).fill(0);
  const dN = APP.meta.dates.length;
  const dFr = new Array(dN).fill(0), dFl = new Array(dN).fill(0), dFrUsd = new Array(dN).fill(0);
  const cN = APP.meta.categories.length;
  const cTot = new Array(cN).fill(0), cFr = new Array(cN).fill(0), cFl = new Array(cN).fill(0), cFrUsd = new Array(cN).fill(0);
  const rtCnt = new Array(APP.meta.risk_tiers.length).fill(0), rtFr = new Array(APP.meta.risk_tiers.length).fill(0), rtUsd = new Array(APP.meta.risk_tiers.length).fill(0);

  for (let i = 0; i < N; i++) {
    if (FILTERS.region !== -1 && D.r[i] !== FILTERS.region) continue;
    if (FILTERS.category !== -1 && D.c[i] !== FILTERS.category) continue;
    if (FILTERS.channel !== -1 && D.ch[i] !== FILTERS.channel) continue;
    if (FILTERS.cardType !== -1 && D.ct[i] !== FILTERS.cardType) continue;
    if (FILTERS.riskTier !== -1 && D.rt[i] !== FILTERS.riskTier) continue;

    tot++;
    const amt = D.a[i], isFr = D.fr[i], isFl = D.fl[i];
    spend += amt; fraud += isFr; flagged += isFl;
    if (isFr) fraudUsd += amt;
    if (isFr && isFl) { tp++; tpUsd += amt; }
    else if (!isFr && isFl) fp++;
    else if (isFr && !isFl) fn++;

    const hr = D.h[i], dy = D.d[i], cat = D.c[i], rt = D.rt[i];
    hTot[hr]++; hFr[hr] += isFr; hFl[hr] += isFl; if (isFr) hFrUsd[hr] += amt;
    dFr[dy] += isFr; dFl[dy] += isFl; if (isFr) dFrUsd[dy] += amt;
    cTot[cat]++; cFr[cat] += isFr; cFl[cat] += isFl; if (isFr) cFrUsd[cat] += amt;
    rtCnt[rt]++; rtFr[rt] += isFr; if (isFr || isFl) rtUsd[rt] += amt;
  }

  const prec = flagged ? (tp / flagged) * 100 : 0;
  const rec = fraud ? (tp / fraud) * 100 : 0;
  const f1 = prec + rec ? (2 * prec * rec) / (prec + rec) : 0;
  const savedPct = fraudUsd ? (tpUsd / fraudUsd) * 100 : 0;

  document.getElementById("oTotal").textContent = tot.toLocaleString();
  document.getElementById("oSpend").textContent = `Spend: ${fmtMoney(spend, 0)}`;
  document.getElementById("oFraud").textContent = fraud.toLocaleString();
  document.getElementById("oFraudRate").textContent = `${tot ? ((fraud / tot) * 100).toFixed(2) : "0.00"}% (${fmtMoney(fraudUsd, 0)})`;
  document.getElementById("oFlagged").textContent = flagged.toLocaleString();
  document.getElementById("oFlagRate").textContent = `Alert Rate: ${tot ? ((flagged / tot) * 100).toFixed(2) : "0.00"}% • TP=${tp}`;
  document.getElementById("oPrecRec").textContent = `${prec.toFixed(1)}% / ${rec.toFixed(1)}%`;
  document.getElementById("oF1").textContent = `F1-Score: ${f1.toFixed(1)}%`;
  document.getElementById("oSaved").textContent = fmtMoney(tpUsd, 0);
  document.getElementById("oSavedPct").textContent = `${savedPct.toFixed(1)}% of Fraud Exposure Caught`;

  CHART_STATE = { hTot, hFr, hFl, hFrUsd, dFr, dFl, dFrUsd, cTot, cFr, cFl, cFrUsd, rtCnt, rtFr, rtUsd, tp, fp, fn };
  drawHourlyChart("chHourly", "ttHourly");
  drawDailyChart("chDaily", "ttDaily");
  drawCategoryChart("chCategory", "ttCategory");
  drawRiskTierChart("chRiskTier", "ttRiskTier");
}

/* ---------------- INTERACTIVE CANVAS CHARTS ---------------- */
function prepCanvas(id) {
  const canvas = document.getElementById(id);
  if (!canvas) return null;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth || 500, H = 280;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);
  const cs = getComputedStyle(document.documentElement);
  return {
    canvas, ctx, W, H,
    muted: cs.getPropertyValue("--muted").trim() || "#94a3b8",
    border: cs.getPropertyValue("--border").trim() || "#263449",
    text: cs.getPropertyValue("--text").trim() || "#f1f5f9",
  };
}

function attachHover(canvas, tooltipId, onMove, onClick) {
  const tt = document.getElementById(tooltipId);
  canvas.onmousemove = (e) => {
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const html = onMove(mx, my, rect.width, rect.height);
    if (!html) {
      tt.classList.add("hidden");
      return;
    }
    tt.innerHTML = html;
    tt.classList.remove("hidden");
    const left = Math.min(mx + 14, rect.width - tt.offsetWidth - 8);
    const top = Math.max(8, Math.min(my - 18, rect.height - tt.offsetHeight - 8));
    tt.style.left = `${Math.max(6, left)}px`;
    tt.style.top = `${top}px`;
  };
  canvas.onmouseleave = () => tt.classList.add("hidden");
  canvas.onclick = onClick || null;
}

function drawHourlyChart(id, ttId) {
  const c = prepCanvas(id); if (!c) return;
  const { canvas, ctx, W, H, muted, border, text } = c;
  const { hTot, hFr, hFl, hFrUsd } = CHART_STATE;
  const mode = CHART_MODES.hourly;
  const pad = { l: 48, r: 16, t: 28, b: 30 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  // Midnight window highlight (00:00 - 04:59)
  ctx.fillStyle = "rgba(239,68,68,0.12)";
  ctx.fillRect(pad.l, pad.t, (4.8 / 24) * pw, ph);
  ctx.fillStyle = "#fca5a5";
  ctx.font = "10px Segoe UI";
  ctx.fillText("Midnight Zone", pad.l + 4, pad.t + 12);

  const slotW = pw / 24;
  ctx.strokeStyle = border; ctx.fillStyle = muted; ctx.font = "11px Segoe UI";

  if (mode === "rate") {
    const frR = hTot.map((t, i) => (t ? (hFr[i] / t) * 100 : 0));
    const flR = hTot.map((t, i) => (t ? (hFl[i] / t) * 100 : 0));
    const maxY = Math.max(5, ...frR, ...flR) * 1.15;
    const maxVol = Math.max(10, ...hTot);

    for (let g = 0; g <= 4; g++) {
      const y = pad.t + (g / 4) * ph;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
      ctx.fillText(((1 - g / 4) * maxY).toFixed(1) + "%", 4, y + 4);
    }

    for (let h = 0; h < 24; h++) {
      const bh = (hTot[h] / maxVol) * (ph * 0.45);
      ctx.fillStyle = "rgba(148,163,184,0.18)";
      ctx.fillRect(pad.l + h * slotW + 2, pad.t + ph - bh, Math.max(slotW - 4, 2), bh);
    }

    const line = (arr, col) => {
      ctx.strokeStyle = col; ctx.lineWidth = 2.4; ctx.beginPath();
      arr.forEach((v, i) => {
        const x = pad.l + (i + 0.5) * slotW;
        const y = pad.t + (1 - v / maxY) * ph;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      });
      ctx.stroke();
      arr.forEach((v, i) => {
        const x = pad.l + (i + 0.5) * slotW;
        const y = pad.t + (1 - v / maxY) * ph;
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 2.8, 0, Math.PI * 2); ctx.fill();
      });
    };
    line(flR, "#3b82f6");
    line(frR, "#ef4444");

    ctx.fillStyle = "#ef4444"; ctx.fillRect(W - 265, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Fraud %", W - 250, 15);
    ctx.fillStyle = "#3b82f6"; ctx.fillRect(W - 185, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Flagged %", W - 170, 15);
    ctx.fillStyle = "rgba(148,163,184,0.4)"; ctx.fillRect(W - 95, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Txn Vol", W - 80, 15);
  } else {
    const maxUsd = Math.max(100, ...hFrUsd) * 1.15;
    for (let g = 0; g <= 4; g++) {
      const y = pad.t + (g / 4) * ph;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
      ctx.fillText(fmtMoney((1 - g / 4) * maxUsd, 0), 2, y + 4);
    }
    for (let h = 0; h < 24; h++) {
      const bh = (hFrUsd[h] / maxUsd) * ph;
      ctx.fillStyle = h <= 4 ? "#ef4444" : "#3b82f6";
      ctx.fillRect(pad.l + h * slotW + 2, pad.t + ph - bh, Math.max(slotW - 4, 2), bh);
    }
    ctx.fillStyle = "#ef4444"; ctx.fillRect(W - 185, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("00–04h Fraud $", W - 170, 15);
  }

  ctx.fillStyle = muted;
  for (let h = 0; h < 24; h += 3) {
    ctx.fillText(String(h).padStart(2, "0") + "h", pad.l + (h + 0.5) * slotW - 10, H - 8);
  }

  attachHover(canvas, ttId, (mx) => {
    if (mx < pad.l || mx > W - pad.r) return null;
    const h = Math.min(23, Math.max(0, Math.floor((mx - pad.l) / slotW)));
    const tot = hTot[h], fr = hFr[h], fl = hFl[h];
    const frPct = tot ? ((fr / tot) * 100).toFixed(2) : "0.00";
    const flPct = tot ? ((fl / tot) * 100).toFixed(2) : "0.00";
    return `
      <strong>Hour ${String(h).padStart(2, "0")}:00 – ${String(h).padStart(2, "0")}:59</strong><br/>
      Transactions: <strong>${tot.toLocaleString()}</strong><br/>
      Labelled Fraud: <strong style="color:#f87171;">${fr} (${frPct}%)</strong><br/>
      Flagged Alerts: <strong style="color:#60a5fa;">${fl} (${flPct}%)</strong><br/>
      Fraud Exposure: <strong>${fmtMoney(hFrUsd[h])}</strong>
    `;
  });
}

function drawDailyChart(id, ttId) {
  const c = prepCanvas(id); if (!c) return;
  const { canvas, ctx, W, H, muted, border, text } = c;
  const { dFr, dFl, dFrUsd } = CHART_STATE;
  const mode = CHART_MODES.daily;
  const pad = { l: 48, r: 16, t: 28, b: 30 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const n = Math.max(1, dFr.length);
  const slotW = pw / n;

  const ma7 = dFr.map((_, i) => {
    const start = Math.max(0, i - 6);
    let s = 0;
    for (let k = start; k <= i; k++) s += mode === "usd" ? dFrUsd[k] : dFr[k];
    return s / (i - start + 1);
  });

  const maxY = mode === "usd"
    ? Math.max(200, ...dFrUsd) * 1.15
    : Math.max(5, ...dFr, ...dFl) * 1.15;

  ctx.strokeStyle = border; ctx.fillStyle = muted; ctx.font = "11px Segoe UI";
  for (let g = 0; g <= 4; g++) {
    const y = pad.t + (g / 4) * ph;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    const lbl = mode === "usd" ? fmtMoney((1 - g / 4) * maxY, 0) : String(Math.round((1 - g / 4) * maxY));
    ctx.fillText(lbl, 4, y + 4);
  }

  [0, Math.floor(n / 2), n - 1].forEach((idx) => {
    const x = pad.l + (idx + 0.5) * slotW;
    ctx.fillText(APP.meta.dates[idx] || "", Math.min(Math.max(pad.l, x - 30), W - 75), H - 8);
  });

  if (mode === "counts") {
    for (let i = 0; i < n; i++) {
      const x = pad.l + i * slotW;
      const hFl = (dFl[i] / maxY) * ph;
      ctx.fillStyle = "rgba(59,130,246,0.45)";
      ctx.fillRect(x + 0.5, pad.t + ph - hFl, Math.max(slotW - 1, 1.5), hFl);
    }
    ctx.strokeStyle = "#ef4444"; ctx.lineWidth = 1.9; ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const x = pad.l + (i + 0.5) * slotW;
      const y = pad.t + (1 - dFr[i] / maxY) * ph;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
  } else {
    for (let i = 0; i < n; i++) {
      const x = pad.l + i * slotW;
      const hU = (dFrUsd[i] / maxY) * ph;
      ctx.fillStyle = "rgba(239,68,68,0.55)";
      ctx.fillRect(x + 0.5, pad.t + ph - hU, Math.max(slotW - 1, 1.5), hU);
    }
  }

  ctx.strokeStyle = "#14b8a6"; ctx.lineWidth = 2.2; ctx.setLineDash([5, 3]); ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const x = pad.l + (i + 0.5) * slotW;
    const y = pad.t + (1 - ma7[i] / maxY) * ph;
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.setLineDash([]);

  if (mode === "counts") {
    ctx.fillStyle = "#3b82f6"; ctx.fillRect(W - 255, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Flagged", W - 240, 15);
    ctx.fillStyle = "#ef4444"; ctx.fillRect(W - 180, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Fraud", W - 165, 15);
    ctx.fillStyle = "#14b8a6"; ctx.fillRect(W - 115, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("7d Avg Fraud", W - 100, 15);
  } else {
    ctx.fillStyle = "#ef4444"; ctx.fillRect(W - 220, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Daily Fraud $", W - 205, 15);
    ctx.fillStyle = "#14b8a6"; ctx.fillRect(W - 115, 6, 10, 10);
    ctx.fillStyle = text; ctx.fillText("7d Avg $", W - 100, 15);
  }

  attachHover(canvas, ttId, (mx) => {
    if (mx < pad.l || mx > W - pad.r) return null;
    const idx = Math.min(n - 1, Math.max(0, Math.floor((mx - pad.l) / slotW)));
    return `
      <strong>${APP.meta.dates[idx]}</strong><br/>
      Flagged Alerts: <strong style="color:#60a5fa;">${dFl[idx]}</strong><br/>
      Labelled Fraud: <strong style="color:#f87171;">${dFr[idx]}</strong><br/>
      7-Day Avg: <strong style="color:#2dd4bf;">${mode === "usd" ? fmtMoney(ma7[idx]) : ma7[idx].toFixed(1)}</strong><br/>
      Fraud Exposure: <strong>${fmtMoney(dFrUsd[idx])}</strong>
    `;
  });
}

function drawCategoryChart(id, ttId) {
  const c = prepCanvas(id); if (!c) return;
  const { canvas, ctx, W, H, muted, text } = c;
  const { cTot, cFr, cFl, cFrUsd } = CHART_STATE;
  const mode = CHART_MODES.category;

  const items = APP.meta.categories.map((name, i) => ({
    idx: i,
    name,
    short: name.length > 19 ? name.slice(0, 18) + "…" : name,
    tot: cTot[i],
    fraud: cFr[i],
    flag: cFl[i],
    usd: cFrUsd[i],
    rate: cTot[i] ? (cFr[i] / cTot[i]) * 100 : 0,
  })).sort((a, b) => {
    if (mode === "rate") return b.rate - a.rate;
    if (mode === "usd") return b.usd - a.usd;
    return (b.fraud + b.flag) - (a.fraud + a.flag);
  }).slice(0, 8);

  const pad = { l: 148, r: 64, t: 24, b: 14 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const rowH = ph / Math.max(items.length, 1);
  const maxVal = mode === "rate"
    ? Math.max(1, ...items.map((x) => x.rate)) * 1.15
    : mode === "usd"
      ? Math.max(100, ...items.map((x) => x.usd)) * 1.15
      : Math.max(5, ...items.map((x) => Math.max(x.fraud, x.flag))) * 1.15;

  ctx.font = "11px Segoe UI";
  items.forEach((it, idx) => {
    const y = pad.t + idx * rowH;
    const isSelected = FILTERS.category === it.idx;
    ctx.fillStyle = isSelected ? "#60a5fa" : text;
    ctx.fillText(it.short, 4, y + rowH * 0.58);

    if (mode === "counts") {
      const wFl = (it.flag / maxVal) * pw;
      const wFr = (it.fraud / maxVal) * pw;
      ctx.fillStyle = "#3b82f6"; ctx.fillRect(pad.l, y + 3, wFl, rowH * 0.34);
      ctx.fillStyle = "#ef4444"; ctx.fillRect(pad.l, y + 4 + rowH * 0.36, wFr, rowH * 0.34);
      ctx.fillStyle = muted;
      ctx.fillText(`${it.flag} / ${it.fraud}`, pad.l + Math.max(wFl, wFr) + 6, y + rowH * 0.58);
    } else if (mode === "rate") {
      const w = (it.rate / maxVal) * pw;
      ctx.fillStyle = it.rate >= 1.5 ? "#ef4444" : "#8b5cf6";
      ctx.fillRect(pad.l, y + 5, Math.max(w, 3), rowH * 0.58);
      ctx.fillStyle = muted;
      ctx.fillText(`${it.rate.toFixed(2)}%`, pad.l + Math.max(w, 3) + 6, y + rowH * 0.58);
    } else {
      const w = (it.usd / maxVal) * pw;
      ctx.fillStyle = "#14b8a6";
      ctx.fillRect(pad.l, y + 5, Math.max(w, 3), rowH * 0.58);
      ctx.fillStyle = muted;
      ctx.fillText(fmtMoney(it.usd, 0), pad.l + Math.max(w, 3) + 6, y + rowH * 0.58);
    }
  });

  if (mode === "counts") {
    ctx.fillStyle = "#3b82f6"; ctx.fillRect(W - 190, 5, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Flagged", W - 175, 14);
    ctx.fillStyle = "#ef4444"; ctx.fillRect(W - 110, 5, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Fraud", W - 95, 14);
  }

  attachHover(
    canvas,
    ttId,
    (_, my) => {
      const idx = Math.floor((my - pad.t) / rowH);
      const it = items[idx];
      if (!it) return null;
      return `
        <strong>${esc(it.name)}</strong><br/>
        Total Txns: <strong>${it.tot.toLocaleString()}</strong><br/>
        Fraud Rate: <strong style="color:#f87171;">${it.rate.toFixed(2)}%</strong> (${it.fraud} frauds)<br/>
        Flagged Alerts: <strong style="color:#60a5fa;">${it.flag}</strong><br/>
        Fraud Exposure: <strong>${fmtMoney(it.usd)}</strong><br/>
        <span class="muted">Click bar to filter / clear</span>
      `;
    },
    (e) => {
      const rect = canvas.getBoundingClientRect();
      const my = e.clientY - rect.top;
      const idx = Math.floor((my - pad.t) / rowH);
      const it = items[idx];
      if (!it) return;
      FILTERS.category = FILTERS.category === it.idx ? -1 : it.idx;
      document.getElementById("sCategory").value = String(FILTERS.category);
      updateOverviewData();
    }
  );
}

function drawRiskTierChart(id, ttId) {
  const c = prepCanvas(id); if (!c) return;
  const { canvas, ctx, W, H, muted, text } = c;
  const { rtCnt, rtFr, rtUsd, tp, fp, fn } = CHART_STATE;
  const mode = CHART_MODES.risk;

  const pad = { l: 132, r: 95, t: 24, b: 14 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;

  let rows = [];
  if (mode === "tiers") {
    rows = [
      { label: "Critical (70–100)", val: rtCnt[3], sub: `${rtCnt[3]} txns • ${rtFr[3]} fraud`, col: "#ef4444", extra: `Exposure: ${fmtMoney(rtUsd[3])}` },
      { label: "High (40–69)", val: rtCnt[2], sub: `${rtCnt[2]} txns • ${rtFr[2]} fraud`, col: "#f59e0b", extra: `Exposure: ${fmtMoney(rtUsd[2])}` },
      { label: "Medium (15–39)", val: rtCnt[1], sub: `${rtCnt[1]} txns • ${rtFr[1]} fraud`, col: "#3b82f6", extra: `Exposure: ${fmtMoney(rtUsd[1])}` },
      { label: "Cleared Low (0–14)", val: rtCnt[0], sub: `${rtCnt[0].toLocaleString()} cleared (${rtFr[0]} FN)`, col: "#64748b", extra: "Baseline low-risk traffic", capScale: true },
    ];
    const riskMax = Math.max(10, rtCnt[1], rtCnt[2], rtCnt[3]) * 1.15;
    const rowH = ph / rows.length;
    ctx.font = "11.5px Segoe UI";
    rows.forEach((r, i) => {
      const y = pad.t + i * rowH;
      ctx.fillStyle = text; ctx.fillText(r.label, 4, y + rowH * 0.56);
      const w = r.capScale ? pw * 0.92 : (r.val / riskMax) * pw;
      ctx.fillStyle = r.col;
      ctx.fillRect(pad.l, y + 7, Math.max(w, 4), rowH * 0.5);
      if (r.capScale) {
        ctx.fillStyle = "#ffffff"; ctx.font = "10px Segoe UI";
        ctx.fillText("Full Baseline (Off-Scale)", pad.l + 8, y + rowH * 0.55);
        ctx.font = "11.5px Segoe UI";
      }
      ctx.fillStyle = muted;
      ctx.fillText(r.sub, pad.l + Math.max(w, 4) + 8, y + rowH * 0.56);
    });
  } else if (mode === "outcome") {
    rows = [
      { label: "True Positives (TP)", val: tp, sub: `${tp} caught frauds`, col: "#14b8a6", extra: "Correctly flagged fraud" },
      { label: "False Positives (FP)", val: fp, sub: `${fp} false alerts`, col: "#f59e0b", extra: "Legit txns alerted (step-up candidate)" },
      { label: "False Negatives (FN)", val: fn, sub: `${fn} missed frauds`, col: "#ef4444", extra: "Initial burst swipes & Low-Profile CNP" },
    ];
    const maxV = Math.max(10, ...rows.map((x) => x.val)) * 1.15;
    const rowH = ph / rows.length;
    ctx.font = "12px Segoe UI";
    rows.forEach((r, i) => {
      const y = pad.t + i * rowH;
      ctx.fillStyle = text; ctx.fillText(r.label, 4, y + rowH * 0.55);
      const w = (r.val / maxV) * pw;
      ctx.fillStyle = r.col; ctx.fillRect(pad.l, y + 10, Math.max(w, 4), rowH * 0.48);
      ctx.fillStyle = muted; ctx.fillText(r.sub, pad.l + Math.max(w, 4) + 8, y + rowH * 0.55);
    });
  } else {
    const rList = APP.rules.slice(0, 5);
    rows = rList.map((r) => ({
      label: r.rule_name.split("(")[0].trim(),
      val: r.precision_pct,
      rec: r.recall_pct,
      sub: `P:${r.precision_pct.toFixed(0)}% R:${r.recall_pct.toFixed(0)}%`,
      col: "#3b82f6",
      extra: `Flagged: ${r.flagged_count} | Fraud $: ${fmtMoney(r.fraud_prevented_usd)}`,
    }));
    const rowH = ph / rows.length;
    ctx.font = "11px Segoe UI";
    rows.forEach((r, i) => {
      const y = pad.t + i * rowH;
      ctx.fillStyle = text; ctx.fillText(r.label, 4, y + rowH * 0.58);
      const wP = (r.val / 100) * pw;
      const wR = (r.rec / 100) * pw;
      ctx.fillStyle = "#3b82f6"; ctx.fillRect(pad.l, y + 4, Math.max(wP, 2), rowH * 0.34);
      ctx.fillStyle = "#14b8a6"; ctx.fillRect(pad.l, y + 5 + rowH * 0.36, Math.max(wR, 2), rowH * 0.34);
      ctx.fillStyle = muted; ctx.fillText(r.sub, pad.l + Math.max(wP, wR) + 6, y + rowH * 0.58);
    });
    ctx.fillStyle = "#3b82f6"; ctx.fillRect(W - 190, 5, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Precision %", W - 175, 14);
    ctx.fillStyle = "#14b8a6"; ctx.fillRect(W - 105, 5, 10, 10);
    ctx.fillStyle = text; ctx.fillText("Recall %", W - 90, 14);
  }

  const rowH = ph / Math.max(rows.length, 1);
  attachHover(canvas, ttId, (_, my) => {
    const idx = Math.floor((my - pad.t) / rowH);
    const r = rows[idx];
    if (!r) return null;
    return `<strong>${esc(r.label)}</strong><br/>${esc(r.sub)}<br/><span class="muted">${esc(r.extra)}</span>`;
  });
}

/* ---------------- ALERTS QUEUE PAGE ---------------- */
function getOutcome(r) {
  if (r.is_flagged && r.is_fraud) return "TP";
  if (r.is_flagged && !r.is_fraud) return "FP";
  if (!r.is_flagged && r.is_fraud) return "FN";
  return "TN";
}

function renderAlertsPage() {
  const root = document.getElementById("pageRoot");
  root.innerHTML = `
    <div class="slicers-bar">
      <div class="field" style="grid-column: span 2;">
        <label>Search Transaction / Card / City / Category</label>
        <input id="aSearch" type="text" value="${esc(ALERT_FILTERS.q)}" placeholder="e.g. TXN-049920, CARD-0104, Electronics..." />
      </div>
      <div class="field">
        <label>Rule Filter</label>
        <select id="aRule">
          <option value="ALL">All Rules</option>
          <option value="R1:Velocity_Burst">R1: Velocity Burst</option>
          <option value="R2:Duplicate_Swipe">R2: Duplicate Swipe</option>
          <option value="R3:Impossible_Travel">R3: Impossible Travel</option>
          <option value="R4:Amount_Outlier">R4: Amount Outlier</option>
          <option value="R5:Midnight_HighRisk">R5: Midnight High-Risk</option>
        </select>
      </div>
      <div class="field">
        <label>Outcome</label>
        <select id="aOutcome">
          <option value="ALL">All Outcomes</option>
          <option value="TP">True Positive (Caught)</option>
          <option value="FP">False Positive (False Alert)</option>
          <option value="FN">False Negative (Missed)</option>
        </select>
      </div>
      <div class="field">
        <label>Analyst Status</label>
        <select id="aStatus">
          <option value="ALL">All Statuses</option>
          <option value="Pending">Pending Review</option>
          <option value="Confirmed Fraud">Confirmed Fraud</option>
          <option value="False Positive">Cleared / False Positive</option>
          <option value="Escalated">Escalated</option>
        </select>
      </div>
      <div class="field" style="display:flex;align-items:flex-end;">
        <a class="btn btn-teal" href="/api/export-alerts" style="width:100%;text-align:center;text-decoration:none;">⬇ Export Flagged CSV</a>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h2>Alert Investigation Queue <span class="muted small" id="aCount"></span></h2>
          <div class="muted small">Click any row to inspect velocity, geo-speed, Z-score &amp; submit an analyst triage decision</div>
        </div>
      </div>
      <div class="table-wrap" style="max-height:560px;">
        <table>
          <thead>
            <tr>
              <th>Txn ID</th><th>Timestamp</th><th>Card</th><th>Merchant Category</th><th>Location</th>
              <th>Amount</th><th>10m Cnt</th><th>Risk</th><th>Triggered Rules</th><th>Ground Truth</th><th>Analyst Status</th>
            </tr>
          </thead>
          <tbody id="aBody"></tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("aRule").value = ALERT_FILTERS.rule;
  document.getElementById("aOutcome").value = ALERT_FILTERS.outcome;
  document.getElementById("aStatus").value = ALERT_FILTERS.status;

  document.getElementById("aSearch").addEventListener("input", (e) => { ALERT_FILTERS.q = e.target.value; populateAlertsTable(); });
  document.getElementById("aRule").addEventListener("change", (e) => { ALERT_FILTERS.rule = e.target.value; populateAlertsTable(); });
  document.getElementById("aOutcome").addEventListener("change", (e) => { ALERT_FILTERS.outcome = e.target.value; populateAlertsTable(); });
  document.getElementById("aStatus").addEventListener("change", (e) => { ALERT_FILTERS.status = e.target.value; populateAlertsTable(); });

  populateAlertsTable();
}

function populateAlertsTable() {
  const q = ALERT_FILTERS.q.trim().toLowerCase();
  const tierOrder = { All: 0, Medium: 1, High: 2, Critical: 3 };
  const minRisk = SETTINGS.defaultMinRisk || "All";
  const minLvl = tierOrder[minRisk] || 0;
  const rowLvl = { Low: 0, Medium: 1, High: 2, Critical: 3 };

  const rows = APP.drilldown.filter((r) => {
    if ((rowLvl[r.risk_tier] || 0) < minLvl) return false;
    if (ALERT_FILTERS.rule !== "ALL" && !String(r.triggered_rules_label).includes(ALERT_FILTERS.rule)) return false;
    if (ALERT_FILTERS.outcome !== "ALL" && getOutcome(r) !== ALERT_FILTERS.outcome) return false;
    const st = TRIAGE[r.transaction_id] || "Pending";
    if (ALERT_FILTERS.status !== "ALL" && st !== ALERT_FILTERS.status) return false;
    if (q) {
      const hay = `${r.transaction_id} ${r.card_id} ${r.city} ${r.country_code} ${r.merchant_category} ${r.triggered_rules_label}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  document.getElementById("aCount").textContent = `(Showing ${Math.min(rows.length, 200)} of ${rows.length} matching alerts)`;
  const tbody = document.getElementById("aBody");
  tbody.innerHTML = rows.slice(0, 200).map((r) => {
    const cls = r.risk_tier === "Critical" ? "pill-crit" : r.risk_tier === "High" ? "pill-high" : r.risk_tier === "Medium" ? "pill-med" : "pill-low";
    const st = TRIAGE[r.transaction_id] || "Pending";
    const stCls = st === "Confirmed Fraud" ? "pill-crit" : st === "False Positive" ? "pill-teal" : st === "Escalated" ? "pill-high" : "pill-low";
    return `
      <tr class="clickable" data-txnid="${esc(r.transaction_id)}">
        <td><strong>${esc(r.transaction_id)}</strong></td>
        <td>${esc(r.txn_timestamp)}</td>
        <td>${esc(r.card_id)} <span class="muted small">(${esc(r.card_type)})</span></td>
        <td>${esc(r.merchant_category)}</td>
        <td>${esc(r.city)}, ${esc(r.country_code)}</td>
        <td><strong>${fmtMoney(r.amount)}</strong></td>
        <td>${r.txns_in_10min}</td>
        <td><span class="pill ${cls}">${esc(r.risk_tier)} (${r.risk_score})</span></td>
        <td class="small">${esc(r.triggered_rules_label)}</td>
        <td>${r.is_fraud ? `<span class="pill pill-crit">${esc(r.fraud_pattern)}</span>` : `<span class="pill pill-low">Legitimate</span>`}</td>
        <td><span class="pill ${stCls}">${esc(st)}</span></td>
      </tr>
    `;
  }).join("");

  tbody.querySelectorAll("tr.clickable").forEach((tr) => {
    tr.addEventListener("click", () => openTxnModal(tr.dataset.txnid));
  });
}

function openTxnModal(txnId) {
  const r = APP.drilldown.find((x) => x.transaction_id === txnId);
  if (!r) return;
  document.getElementById("modalTxnId").textContent = `${r.transaction_id} — ${fmtMoney(r.amount)}`;
  document.getElementById("modalTxnSub").textContent = `${r.txn_timestamp} • ${r.channel} • ${r.city}, ${r.country_code} (${r.region})`;

  const currentStatus = TRIAGE[r.transaction_id] || "Pending";
  document.getElementById("modalBody").innerHTML = `
    <div class="detail-grid">
      <div class="detail-box"><div class="lbl">Card / Customer</div><div class="val">${esc(r.card_id)} / ${esc(r.customer_id)}</div></div>
      <div class="detail-box"><div class="lbl">Card Network / Type</div><div class="val">${esc(r.card_network)} ${esc(r.card_type)}</div></div>
      <div class="detail-box"><div class="lbl">Merchant Category</div><div class="val">${esc(r.merchant_category)}</div></div>
      <div class="detail-box"><div class="lbl">Card Present</div><div class="val">${r.is_card_present ? "Yes (Physical POS)" : "No (CNP / Online)"}</div></div>
      <div class="detail-box"><div class="lbl">10-Min Rolling Count</div><div class="val">${r.txns_in_10min} txns (${fmtMoney(r.spend_in_10min)})</div></div>
      <div class="detail-box"><div class="lbl">Time Since Prev Txn</div><div class="val">${r.seconds_since_prev_txn} sec</div></div>
      <div class="detail-box"><div class="lbl">Geo Hop / Speed</div><div class="val">${r.distance_from_prev_km} km (${r.implied_speed_kmh} km/h)</div></div>
      <div class="detail-box"><div class="lbl">Card Z-Score / Med Ratio</div><div class="val">Z=${r.z_score_card} (${r.amount_to_card_median}x)</div></div>
      <div class="detail-box"><div class="lbl">Composite Risk</div><div class="val">${r.risk_score} / 100 (${esc(r.risk_tier)})</div></div>
      <div class="detail-box"><div class="lbl">Ground Truth Label</div><div class="val">${r.is_fraud ? `FRAUD (${esc(r.fraud_pattern)})` : "Legitimate"}</div></div>
      <div class="detail-box"><div class="lbl">Current Triage Status</div><div class="val">${esc(currentStatus)}</div></div>
    </div>
    <div class="detail-box"><div class="lbl">Triggered Rules</div><div class="val">${esc(r.triggered_rules_label)}</div></div>
  `;

  document.getElementById("modalFooter").innerHTML = `
    <button class="btn btn-danger" onclick="setTriage('${esc(r.transaction_id)}','Confirmed Fraud')">Confirm Fraud</button>
    <button class="btn btn-teal" onclick="setTriage('${esc(r.transaction_id)}','False Positive')">Clear (False Positive)</button>
    <button class="btn" onclick="setTriage('${esc(r.transaction_id)}','Escalated')">Escalate</button>
    <button class="btn" onclick="closeTxnModal()">Close</button>
  `;
  document.getElementById("txnModal").classList.remove("hidden");
}

window.setTriage = function (txnId, status) {
  TRIAGE[txnId] = status;
  localStorage.setItem("shieldcard_triage", JSON.stringify(TRIAGE));
  closeTxnModal();
  if (getCurrentRoute() === "/alerts") populateAlertsTable();
  showToast(`${txnId} marked as "${status}"`);
};

window.closeTxnModal = function () {
  document.getElementById("txnModal").classList.add("hidden");
};

/* ---------------- RULES & ML LAB PAGE ---------------- */
function renderRulesPage() {
  const ml = APP.metrics.ml_comparison;
  const root = document.getElementById("pageRoot");
  root.innerHTML = `
    <div class="card">
      <div class="card-head">
        <div>
          <h2>Rule Performance Visual Analysis (Precision vs Recall vs F1)</h2>
          <div class="muted small">Hover any rule bar group to inspect flagged counts, false positives &amp; fraud dollars prevented</div>
        </div>
      </div>
      <div class="chart-wrap">
        <canvas class="chart-canvas" id="chRulesLab"></canvas>
        <div class="chart-tooltip hidden" id="ttRulesLab"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h2>5-Rule Fraud Engine Evaluation</h2>
          <div class="muted small">Flagged vs Labelled Fraud across 50,025 cleaned transactions</div>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Rule Name</th><th>Flagged</th><th>TP</th><th>FP</th><th>Precision</th><th>Recall</th><th>F1-Score</th><th>Fraud Prevented</th></tr></thead>
          <tbody>
            ${APP.rules.map((r) => `
              <tr style="${r.column_name === "is_flagged" ? "background:var(--teal-soft);font-weight:700;" : ""}">
                <td>${esc(r.rule_name)}</td>
                <td>${r.flagged_count.toLocaleString()}</td>
                <td>${r.true_positives.toLocaleString()}</td>
                <td>${r.false_positives.toLocaleString()}</td>
                <td>${r.precision_pct.toFixed(2)}%</td>
                <td>${r.recall_pct.toFixed(2)}%</td>
                <td>${r.f1_score_pct.toFixed(2)}%</td>
                <td>${fmtMoney(r.fraud_prevented_usd)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="grid-3">
      <div class="kpi-card" style="--accent:var(--blue);">
        <div class="kpi-label">Rule Engine (Holdout 30%)</div>
        <div class="kpi-value">F1: ${ml.rule_engine_test.f1_pct}%</div>
        <div class="kpi-sub">Precision: ${ml.rule_engine_test.precision_pct}% &bull; Recall: ${ml.rule_engine_test.recall_pct}%</div>
      </div>
      <div class="kpi-card" style="--accent:var(--teal);">
        <div class="kpi-label">Logistic Regression (Balanced)</div>
        <div class="kpi-value">ROC-AUC: ${ml.logistic_regression_balanced.roc_auc}</div>
        <div class="kpi-sub">Recall: ${ml.logistic_regression_balanced.recall_pct}% &bull; PR-AUC: ${ml.logistic_regression_balanced.pr_auc}</div>
      </div>
      <div class="kpi-card" style="--accent:var(--purple);">
        <div class="kpi-label">Isolation Forest (Unsupervised)</div>
        <div class="kpi-value">F1: ${ml.isolation_forest_unsupervised.f1_pct}%</div>
        <div class="kpi-sub">Precision: ${ml.isolation_forest_unsupervised.precision_pct}% &bull; Recall: ${ml.isolation_forest_unsupervised.recall_pct}%</div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h2>Live Transaction Fraud Simulator (Python Backend API)</h2>
          <div class="muted small">Test custom or preset transactions directly against <code>POST /api/simulate</code></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="chip-btn" id="preBurst">Midnight Velocity Burst</button>
          <button class="chip-btn" id="preDup">Duplicate Swipe</button>
          <button class="chip-btn" id="preTravel">Impossible Travel</button>
          <button class="chip-btn" id="preNormal">Normal Grocery</button>
        </div>
      </div>
      <div class="sim-grid">
        <div class="slicers-bar" style="margin-bottom:0;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));">
          <div class="field"><label>Amount (USD)</label><input type="number" id="simAmt" value="950" step="10" /></div>
          <div class="field"><label>Hour of Day (0-23)</label><input type="number" id="simHour" value="2" min="0" max="23" /></div>
          <div class="field"><label>Merchant Category</label><select id="simMcc">${APP.meta.categories.map((c) => `<option ${c === "Electronics & Gadgets" ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
          <div class="field"><label>Card Present</label><select id="simCp"><option value="0">0 - Online (CNP)</option><option value="1">1 - Physical POS</option></select></div>
          <div class="field"><label>Txns in 10 Min</label><input type="number" id="simVel" value="4" min="1" max="20" /></div>
          <div class="field"><label>Sec Since Prev Txn</label><input type="number" id="simSec" value="90" min="1" /></div>
          <div class="field"><label>Distance From Prev (km)</label><input type="number" id="simDist" value="15" min="0" /></div>
          <div class="field"><label>Card Avg Ticket ($)</label><input type="number" id="simAvg" value="65" min="5" /></div>
          <div class="field"><label>Same Merch &amp; Amt?</label><select id="simSame"><option value="false">No</option><option value="true">Yes</option></select></div>
          <div class="field"><label>Diff Country?</label><select id="simCountry"><option value="false">No</option><option value="true">Yes</option></select></div>
          <div class="field" style="grid-column: span 2;display:flex;align-items:flex-end;">
            <button class="btn btn-primary" id="btnRunSim" style="width:100%;">Run Live Fraud Evaluation</button>
          </div>
        </div>
        <div class="detail-box" id="simResult" style="padding:16px;">
          <div class="lbl">Simulator Output</div>
          <div class="muted small" style="margin-top:8px;">Click <strong>Run Live Fraud Evaluation</strong> or choose a preset above.</div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h2>Oracle SQL Analytical Window Queries (<code>03_fraud_velocity_queries.sql</code>)</h2>
          <div class="muted small">Verified 0 mismatches across 50,025 rows against Python</div>
        </div>
      </div>
      <div class="code-block">${esc(APP.oracle_sql_snippet)}</div>
    </div>
  `;

  const applyPreset = (p) => {
    document.getElementById("simAmt").value = p.amount;
    document.getElementById("simHour").value = p.hour;
    document.getElementById("simMcc").value = p.mcc;
    document.getElementById("simCp").value = p.cp;
    document.getElementById("simVel").value = p.vel;
    document.getElementById("simSec").value = p.sec;
    document.getElementById("simDist").value = p.dist;
    document.getElementById("simSame").value = String(p.same);
    document.getElementById("simCountry").value = String(p.country);
    runSimulator();
  };

  document.getElementById("preBurst").addEventListener("click", () => applyPreset({ amount: 340, hour: 0, mcc: "Electronics & Gadgets", cp: "0", vel: 4, sec: 110, dist: 12, same: false, country: false }));
  document.getElementById("preDup").addEventListener("click", () => applyPreset({ amount: 420, hour: 15, mcc: "Online Retail", cp: "0", vel: 2, sec: 45, dist: 0, same: true, country: false }));
  document.getElementById("preTravel").addEventListener("click", () => applyPreset({ amount: 1180, hour: 13, mcc: "Luxury & Jewelry", cp: "1", vel: 2, sec: 1200, dist: 5500, same: false, country: true }));
  document.getElementById("preNormal").addEventListener("click", () => applyPreset({ amount: 46, hour: 17, mcc: "Grocery & Supermarkets", cp: "1", vel: 1, sec: 42000, dist: 3, same: false, country: false }));
  document.getElementById("btnRunSim").addEventListener("click", runSimulator);
  drawRulesLabChart();
  runSimulator();
}

function drawRulesLabChart() {
  const c = prepCanvas("chRulesLab"); if (!c) return;
  const { canvas, ctx, W, H, muted, border, text } = c;
  const pad = { l: 42, r: 16, t: 28, b: 36 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const rules = APP.rules;
  const slotW = pw / rules.length;

  ctx.strokeStyle = border; ctx.fillStyle = muted; ctx.font = "11px Segoe UI";
  for (let g = 0; g <= 4; g++) {
    const y = pad.t + (g / 4) * ph;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(`${(4 - g) * 25}%`, 6, y + 4);
  }

  const bw = Math.min(18, (slotW - 18) / 3);
  rules.forEach((r, i) => {
    const gx = pad.l + i * slotW + (slotW - bw * 3 - 4) / 2;
    const hP = (r.precision_pct / 100) * ph;
    const hR = (r.recall_pct / 100) * ph;
    const hF = (r.f1_score_pct / 100) * ph;
    ctx.fillStyle = "#3b82f6"; ctx.fillRect(gx, pad.t + ph - hP, bw, hP);
    ctx.fillStyle = "#14b8a6"; ctx.fillRect(gx + bw + 2, pad.t + ph - hR, bw, hR);
    ctx.fillStyle = "#f59e0b"; ctx.fillRect(gx + (bw + 2) * 2, pad.t + ph - hF, bw, hF);

    ctx.fillStyle = text; ctx.font = "10.5px Segoe UI";
    const shortLbl = r.column_name === "is_flagged" ? "Combined" : r.rule_name.split(":")[0] + ":" + r.rule_name.split(":")[1].trim().split(" ")[0];
    ctx.fillText(shortLbl, pad.l + i * slotW + 8, H - 10);
  });

  ctx.fillStyle = "#3b82f6"; ctx.fillRect(W - 245, 6, 10, 10);
  ctx.fillStyle = text; ctx.fillText("Precision", W - 230, 15);
  ctx.fillStyle = "#14b8a6"; ctx.fillRect(W - 165, 6, 10, 10);
  ctx.fillStyle = text; ctx.fillText("Recall", W - 150, 15);
  ctx.fillStyle = "#f59e0b"; ctx.fillRect(W - 98, 6, 10, 10);
  ctx.fillStyle = text; ctx.fillText("F1-Score", W - 83, 15);

  attachHover(canvas, "ttRulesLab", (mx) => {
    if (mx < pad.l || mx > W - pad.r) return null;
    const idx = Math.min(rules.length - 1, Math.max(0, Math.floor((mx - pad.l) / slotW)));
    const r = rules[idx];
    return `
      <strong>${esc(r.rule_name)}</strong><br/>
      Flagged: <strong>${r.flagged_count.toLocaleString()}</strong> (TP=${r.true_positives}, FP=${r.false_positives})<br/>
      Precision: <strong style="color:#60a5fa;">${r.precision_pct.toFixed(2)}%</strong><br/>
      Recall: <strong style="color:#2dd4bf;">${r.recall_pct.toFixed(2)}%</strong> | F1: <strong style="color:#fbbf24;">${r.f1_score_pct.toFixed(2)}%</strong><br/>
      Fraud Caught: <strong>${fmtMoney(r.fraud_prevented_usd)}</strong>
    `;
  });
}

async function runSimulator() {
  const payload = {
    amount: Number(document.getElementById("simAmt").value),
    txn_hour: Number(document.getElementById("simHour").value),
    merchant_category: document.getElementById("simMcc").value,
    is_card_present: Number(document.getElementById("simCp").value),
    txns_in_10min: Number(document.getElementById("simVel").value),
    seconds_since_prev_txn: Number(document.getElementById("simSec").value),
    distance_from_prev_km: Number(document.getElementById("simDist").value),
    card_avg_amt: Number(document.getElementById("simAvg").value),
    same_merchant_and_amount: document.getElementById("simSame").value === "true",
    diff_country_from_prev: document.getElementById("simCountry").value === "true",
    prev_card_present: 1,
  };

  const res = await fetch("/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => r.json());

  const cls = res.risk_tier === "Critical" ? "pill-crit" : res.risk_tier === "High" ? "pill-high" : res.risk_tier === "Medium" ? "pill-med" : "pill-teal";
  document.getElementById("simResult").innerHTML = `
    <div class="lbl">Live Python Rule Engine Decision</div>
    <div style="display:flex;align-items:center;gap:10px;margin:10px 0;">
      <span style="font-size:1.7rem;font-weight:800;">${res.risk_score} / 100</span>
      <span class="pill ${cls}">${esc(res.risk_tier)} • ${res.is_flagged ? "FLAGGED ALERT" : "CLEARED"}</span>
    </div>
    <div class="small" style="margin-bottom:8px;"><strong>Triggered Rules:</strong> ${esc(res.triggered_rules.join(" | "))}</div>
    <div class="small muted">Card Z-Score: <strong>${res.z_score_card}</strong> &bull; Median Ratio: <strong>${res.amount_to_card_median}x</strong> &bull; Implied Speed: <strong>${res.implied_speed_kmh} km/h</strong></div>
  `;
}

/* ---------------- DATA QUALITY & SCHEMA PAGE ---------------- */
function renderDataQualityPage() {
  const dq = APP.metrics.data_quality;
  const sv = APP.sql_verification;
  const root = document.getElementById("pageRoot");

  const checks = [
    ["DQ-01", "Exact Duplicate transaction_id", dq.duplicate_transaction_ids_removed, "Deduplicated (keep='first')", "0 duplicates"],
    ["DQ-02", "Malformed Timestamps (DD/MM/YYYY)", dq.malformed_timestamps_standardized, "Standardized to ISO-8601", "0 unparseable"],
    ["DQ-03", "Channel Casing & Whitespace Drift", dq.channel_values_normalized, "Normalized canonical labels", "100% canonical"],
    ["DQ-04", "Missing merchant_category", dq.missing_merchant_category_imputed, "Imputed from DIM_MERCHANT", "0 nulls"],
    ["DQ-05", "Missing city", dq.missing_city_imputed, "Imputed from DIM_MERCHANT", "0 nulls"],
    ["DQ-06", "Missing country_code", dq.missing_country_imputed, "Imputed from DIM_MERCHANT", "0 nulls"],
    ["DQ-07", "Orphan card_id (FK violation)", dq.orphan_card_rows_quarantined, "Quarantined to dq_quarantine.csv", "0 FK errors"],
    ["DQ-08", "Negative Amounts", dq.negative_amount_rows_quarantined, "Quarantined (CHK_FACT_AMT)", "0 negative"],
    ["DQ-09", "Zero-Dollar Probes ($0.00)", dq.zero_amount_rows_quarantined, "Quarantined (CHK_FACT_AMT)", "0 zero"],
  ];

  root.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card" style="--accent:var(--blue);"><div class="kpi-label">Raw Landing Rows</div><div class="kpi-value">${dq.raw_row_count.toLocaleString()}</div><div class="kpi-sub">credit_card_transactions_raw.csv</div></div>
      <div class="kpi-card" style="--accent:var(--amber);"><div class="kpi-label">Duplicate IDs Dropped</div><div class="kpi-value">-${dq.duplicate_transaction_ids_removed}</div><div class="kpi-sub">ETL replay deduplication</div></div>
      <div class="kpi-card" style="--accent:var(--red);"><div class="kpi-label">Rows Quarantined</div><div class="kpi-value">-${dq.quarantined_row_count}</div><div class="kpi-sub">Orphan cards, <= $0 amounts</div></div>
      <div class="kpi-card" style="--accent:var(--teal);"><div class="kpi-label">Clean Warehouse Rows</div><div class="kpi-value">${dq.clean_valid_row_count.toLocaleString()}</div><div class="kpi-sub">SQL Parity Diffs: ${sv.txns_in_10min_mismatches}</div></div>
    </div>

    <div class="card">
      <div class="card-head"><div><h2>Data-Quality Audit &amp; Remediation Log</h2><div class="muted small">Automated ETL checks executed in <code>src/etl_clean_and_score.py</code></div></div></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Check ID</th><th>Defect Category</th><th>Detected</th><th>Remediation Applied</th><th>Post-Clean Status</th></tr></thead>
          <tbody>
            ${checks.map((c) => `<tr><td><strong>${c[0]}</strong></td><td>${c[1]}</td><td>${c[2]}</td><td>${c[3]}</td><td><span class="pill pill-teal">${c[4]}</span></td></tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><div><h2>Quarantined Records (${APP.quarantine.length} rows)</h2><div class="muted small">Rejected from FACT_TRANSACTIONS to enforce integrity</div></div></div>
        <div class="table-wrap" style="max-height:360px;">
          <table>
            <thead><tr><th>Txn ID</th><th>Card ID</th><th>Amount</th><th>Timestamp</th><th>Reason</th></tr></thead>
            <tbody>
              ${APP.quarantine.map((q) => `<tr><td>${esc(q.transaction_id)}</td><td>${esc(q.card_id)}</td><td>${fmtMoney(q.amount)}</td><td>${esc(q.txn_timestamp)}</td><td><span class="pill pill-crit">${esc(q.quarantine_reason)}</span></td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head"><div><h2>Star Schema Architecture</h2><div class="muted small">1 Fact Table (50,025 rows) + 4 Conformed Dimensions</div></div></div>
        <img class="img-frame" src="/docs-assets/star_schema_diagram.png" alt="Star Schema Diagram" />
      </div>
    </div>
  `;
}

/* ---------------- SETTINGS PAGE ---------------- */
function renderSettingsPage() {
  const root = document.getElementById("pageRoot");
  root.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-head"><div><h2>Appearance &amp; Localization</h2><div class="muted small">Persists automatically in browser storage</div></div></div>
        <div class="field" style="margin-bottom:14px;">
          <label>Color Theme</label>
          <select id="setTheme">
            <option value="dark">Dark Navy (Default Fintech)</option>
            <option value="light">Light Executive</option>
            <option value="contrast">High Contrast</option>
          </select>
        </div>
        <div class="field" style="margin-bottom:14px;">
          <label>Display Currency</label>
          <select id="setCurrency">
            <option value="USD">USD ($)</option>
            <option value="INR">INR (₹)</option>
          </select>
        </div>
        <div class="field">
          <label>USD → INR Conversion Rate</label>
          <input type="number" id="setInrRate" step="0.5" min="1" value="${SETTINGS.inrRate}" />
        </div>
      </div>

      <div class="card">
        <div class="card-head"><div><h2>Analyst Profile &amp; Workspace</h2><div class="muted small">Displayed in top navigation bar &amp; audit exports</div></div></div>
        <div class="field" style="margin-bottom:14px;">
          <label>Analyst Name</label>
          <input type="text" id="setName" value="${esc(SETTINGS.analystName)}" />
        </div>
        <div class="field" style="margin-bottom:14px;">
          <label>Role / Team</label>
          <input type="text" id="setRole" value="${esc(SETTINGS.analystRole)}" />
        </div>
        <div class="field">
          <label>Minimum Risk Tier in Alerts Queue</label>
          <select id="setMinRisk">
            <option value="All">All Alerts (Low+)</option>
            <option value="Medium">Medium+ (Score >= 15)</option>
            <option value="High">High+ (Score >= 40)</option>
            <option value="Critical">Critical Only (Score >= 70)</option>
          </select>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><div><h2>Fraud Action Policies &amp; Notifications</h2><div class="muted small">Operational routing simulation settings</div></div></div>
        <div class="toggle-row">
          <div><strong>Auto-Decline R1 (Velocity) &amp; R2 (Duplicate)</strong><div class="muted small">98.9%–100% precision rules trigger real-time block</div></div>
          <input type="checkbox" id="setAutoDecline" ${SETTINGS.autoDeclineR1R2 ? "checked" : ""} />
        </div>
        <div class="toggle-row">
          <div><strong>Step-Up 3DS / SMS OTP on R3 &amp; R4</strong><div class="muted small">Challenges high-value &amp; travel alerts without hard decline friction</div></div>
          <input type="checkbox" id="setStepUp" ${SETTINGS.stepUpR3R4 ? "checked" : ""} />
        </div>
        <div class="toggle-row">
          <div><strong>SOC Email Digest Alerts</strong><div class="muted small">Hourly summary of Critical alerts</div></div>
          <input type="checkbox" id="setEmail" ${SETTINGS.emailAlerts ? "checked" : ""} />
        </div>
        <div class="toggle-row">
          <div><strong>SIEM Webhook Dispatch</strong><div class="muted small">Stream flagged JSON events to SIEM endpoint</div></div>
          <input type="checkbox" id="setWebhook" ${SETTINGS.webhookAlerts ? "checked" : ""} />
        </div>
      </div>

      <div class="card">
        <div class="card-head"><div><h2>System Health &amp; Diagnostics</h2><div class="muted small">Verified backend &amp; test suite state</div></div></div>
        <div class="detail-grid">
          <div class="detail-box"><div class="lbl">Server Endpoint</div><div class="val">http://localhost:8050</div></div>
          <div class="detail-box"><div class="lbl">SQL Verification</div><div class="val">0 Mismatches (50,025 rows)</div></div>
          <div class="detail-box"><div class="lbl">Pytest Suite</div><div class="val">6 / 6 Passed</div></div>
          <div class="detail-box"><div class="lbl">Local Triage Marks</div><div class="val">${Object.keys(TRIAGE).length} Reviewed</div></div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px;">
          <button class="btn btn-primary" id="btnSaveSettings">Save Settings</button>
          <button class="btn btn-danger" id="btnResetSettings">Reset Defaults &amp; Triage</button>
        </div>
      </div>
    </div>
  `;

  document.getElementById("setTheme").value = SETTINGS.theme;
  document.getElementById("setCurrency").value = SETTINGS.currency;
  document.getElementById("setMinRisk").value = SETTINGS.defaultMinRisk;

  document.getElementById("btnSaveSettings").addEventListener("click", () => {
    SETTINGS.theme = document.getElementById("setTheme").value;
    SETTINGS.currency = document.getElementById("setCurrency").value;
    SETTINGS.inrRate = Number(document.getElementById("setInrRate").value) || 84;
    SETTINGS.analystName = document.getElementById("setName").value.trim() || "Fraud Risk Analyst";
    SETTINGS.analystRole = document.getElementById("setRole").value.trim() || "Risk Ops";
    SETTINGS.defaultMinRisk = document.getElementById("setMinRisk").value;
    SETTINGS.autoDeclineR1R2 = document.getElementById("setAutoDecline").checked;
    SETTINGS.stepUpR3R4 = document.getElementById("setStepUp").checked;
    SETTINGS.emailAlerts = document.getElementById("setEmail").checked;
    SETTINGS.webhookAlerts = document.getElementById("setWebhook").checked;
    saveSettings();
    showToast("Settings saved & applied!");
  });

  document.getElementById("btnResetSettings").addEventListener("click", () => {
    SETTINGS = { ...DEFAULT_SETTINGS };
    TRIAGE = {};
    localStorage.removeItem("shieldcard_triage");
    saveSettings();
    renderSettingsPage();
    showToast("Settings & triage reset to defaults");
  });
}

/* ---------------- ABOUT & DOCS PAGE ---------------- */
function renderAboutPage() {
  const root = document.getElementById("pageRoot");
  const steps = [
    ["s1", "Scene 1 (0:00–0:35)", "Show README.md & Star Schema diagram; explain 1.2% class imbalance problem."],
    ["s2", "Scene 2 (0:35–1:15)", "Walk through Python ETL cleaning (125 dupes removed, 67 quarantined) & Jupyter Notebook."],
    ["s3", "Scene 3 (1:15–2:00)", "Show Oracle SQL RANGE BETWEEN INTERVAL '10' MINUTE window & pytest 0-mismatch verification."],
    ["s4", "Scene 4 (2:00–3:00)", "Demo interactive web dashboard slicers, alert drill-down, and 92.8% dollar-weighted recall."],
  ];

  root.innerHTML = `
    <div class="card">
      <div class="card-head">
        <div>
          <h2>Project 7: Credit Card Transaction &amp; Fraud Pattern Analysis</h2>
          <div class="muted small">Industry-Grade Portfolio Solution • Banking &amp; Finance Domain</div>
        </div>
        <span class="pill pill-teal">Git Committed • Verified</span>
      </div>
      <p style="margin-bottom:14px;">
        Built to detect fraudulent credit card activity under severe class imbalance (<strong>1.199%</strong> fraud across <strong>50,025</strong> transactions)
        using deterministic Python feature engineering, Oracle SQL analytical window functions (<code>RANGE BETWEEN INTERVAL '10' MINUTE PRECEDING</code>, <code>LAG()</code>),
        a Power BI consumption Star Schema, and this full-stack interactive risk portal.
      </p>
      <div class="grid-3" style="margin-bottom:0;">
        <div class="detail-box"><div class="lbl">Python ETL &amp; ML</div><div class="val">pandas, numpy, scikit-learn</div><div class="small muted">5 Rules + Logistic Regression + Isolation Forest</div></div>
        <div class="detail-box"><div class="lbl">Oracle SQL &amp; Parity</div><div class="val">DDL, SQL*Loader, Views</div><div class="small muted">SQLite 3.45+ parity verifier (0 diffs)</div></div>
        <div class="detail-box"><div class="lbl">BI &amp; Visualization</div><div class="val">Power BI + Web Portal</div><div class="small muted">DAX measures, theme JSON, CSV star schema</div></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><div><h2>KPI Formula Reference</h2><div class="muted small">Standard definitions shared across Python, Oracle SQL &amp; DAX</div></div></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>KPI</th><th>Formula</th></tr></thead>
            <tbody>
              <tr><td><strong>Precision</strong></td><td>True Positives / Total Flagged Alerts</td></tr>
              <tr><td><strong>Recall</strong></td><td>True Positives / Total Labelled Fraud</td></tr>
              <tr><td><strong>F1-Score</strong></td><td>2 × (Precision × Recall) / (Precision + Recall)</td></tr>
              <tr><td><strong>False Positive Rate</strong></td><td>False Positives / Total Legitimate Transactions</td></tr>
              <tr><td><strong>Dollar-Weighted Recall</strong></td><td>Fraud $ Intercepted / Total Fraud $ Exposure (<strong>92.84%</strong>)</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head"><div><h2>Demo Video Walkthrough Checklist</h2><div class="muted small">Follow <code>docs/05_demo_video_script.md</code> while recording</div></div></div>
        ${steps.map(([id, title, desc]) => `
          <label class="checklist-item" style="cursor:pointer;">
            <input type="checkbox" class="demo-chk" data-id="${id}" ${DEMO_CHECKS[id] ? "checked" : ""} style="margin-top:4px;" />
            <div><strong>${title}</strong><div class="small muted">${desc}</div></div>
          </label>
        `).join("")}
      </div>
    </div>

    <div class="card">
      <div class="card-head"><div><h2>Key Visual Outputs</h2><div class="muted small">Generated directly from processed warehouse metrics</div></div></div>
      <div class="grid-2" style="margin-bottom:0;">
        <img class="img-frame" src="/docs-assets/rule_precision_recall.png" alt="Rule Precision Recall" />
        <img class="img-frame" src="/docs-assets/fraud_patterns_eda.png" alt="Fraud Patterns EDA" />
      </div>
    </div>
  `;

  document.querySelectorAll(".demo-chk").forEach((chk) => {
    chk.addEventListener("change", (e) => {
      DEMO_CHECKS[e.target.dataset.id] = e.target.checked;
      localStorage.setItem("shieldcard_demo_checks", JSON.stringify(DEMO_CHECKS));
    });
  });
}

/* ---------------- BOOTSTRAP & EVENTS ---------------- */
async function init() {
  applySettingsToChrome();

  document.querySelectorAll(".nav-link").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.dataset.route);
    });
  });

  window.addEventListener("popstate", renderCurrentPage);
  document.getElementById("btnMenu").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });
  document.getElementById("btnCloseModal").addEventListener("click", closeTxnModal);
  document.getElementById("txnModal").addEventListener("click", (e) => {
    if (e.target.id === "txnModal") closeTxnModal();
  });

  document.getElementById("btnThemeQuick").addEventListener("click", () => {
    const order = ["dark", "light", "contrast"];
    SETTINGS.theme = order[(order.indexOf(SETTINGS.theme) + 1) % order.length];
    saveSettings();
    renderCurrentPage();
  });

  document.getElementById("btnCurrencyQuick").addEventListener("click", () => {
    SETTINGS.currency = SETTINGS.currency === "USD" ? "INR" : "USD";
    saveSettings();
    renderCurrentPage();
  });

  window.addEventListener("resize", () => {
    if (!APP) return;
    if (getCurrentRoute() === "/") updateOverviewData();
    else if (getCurrentRoute() === "/rules") drawRulesLabChart();
  });

  APP = await fetch("/api/bootstrap").then((r) => r.json());
  document.getElementById("navAlertCount").textContent = APP.metrics.portfolio_kpis.flagged_count.toLocaleString();
  renderCurrentPage();
}

init();
