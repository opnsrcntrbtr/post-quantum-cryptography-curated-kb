"""Zero-dependency HTML/CSS/JS Explorer UI for the PQC Curated Knowledge Base."""

from __future__ import annotations

EXPLORER_HTML = """<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PQC Curated Knowledge Base Explorer</title>
  <style>
    :root, [data-theme="dark"] {
      --bg: #070b18;
      --bg-grad: radial-gradient(circle at 12% 0%, #172347 0%, #070b18 55%);
      --surface: rgba(17, 24, 46, 0.88);
      --surface-solid: #11182e;
      --surface-alt: rgba(27, 36, 66, 0.82);
      --border: rgba(94, 130, 214, 0.24);
      --text: #e8eef9;
      --muted: #98a9cc;
      --accent: #63a4ff;
      --accent-glow: rgba(99, 164, 255, 0.28);
      --ok: #34d399;
      --warn: #fbbf24;
      --bad: #f87171;
      --shadow: 0 14px 36px rgba(3, 7, 18, 0.55);
      --glass-blur: blur(12px);
    }
    [data-theme="light"] {
      --bg: #f1f5fb;
      --bg-grad: radial-gradient(circle at 12% 0%, #dbeafe 0%, #f1f5fb 55%);
      --surface: rgba(255, 255, 255, 0.92);
      --surface-solid: #ffffff;
      --surface-alt: #f8fafc;
      --border: rgba(30, 58, 138, 0.16);
      --text: #0f172a;
      --muted: #475569;
      --accent: #2563eb;
      --accent-glow: rgba(37, 99, 235, 0.22);
      --ok: #059669;
      --warn: #d97706;
      --bad: #dc2626;
      --shadow: 0 12px 28px rgba(15, 23, 42, 0.10);
      --glass-blur: blur(10px);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      background-image: var(--bg-grad);
      background-attachment: fixed;
      color: var(--text);
      line-height: 1.5;
      min-height: 100vh;
      padding-bottom: 5.5rem;
      transition: background 0.25s ease, color 0.25s ease;
    }
    header {
      padding: 1rem 1.5rem;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
      backdrop-filter: var(--glass-blur);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      position: sticky;
      top: 0;
      z-index: 40;
    }
    .header-brand {
      display: flex;
      align-items: center;
      gap: 0.85rem;
    }
    header h1 { margin: 0; font-size: 1.2rem; letter-spacing: -0.01em; }
    .subtitle { color: var(--muted); font-size: 0.86rem; }
    .header-right {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.65rem;
    }
    .header-actions {
      display: flex;
      align-items: center;
      gap: 0.45rem;
    }
    .health-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      font-size: 0.78rem;
      align-items: center;
    }
    .pill {
      padding: 0.24rem 0.6rem;
      border-radius: 999px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      color: var(--text);
      font-weight: 500;
    }
    .pill.ok { border-color: var(--ok); color: var(--ok); }
    .pill.warn { border-color: var(--warn); color: var(--warn); }
    .pill.bad { border-color: var(--bad); color: var(--bad); }
    .tabs {
      max-width: 1200px;
      margin: 1rem auto 0 auto;
      padding: 0 1.25rem;
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .tab-btn {
      background: var(--surface);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 0.45rem;
      padding: 0.52rem 0.95rem;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    .tab-btn:hover { color: var(--text); border-color: var(--accent); }
    .tab-btn.active {
      background: var(--accent);
      color: #ffffff;
      border-color: var(--accent);
      box-shadow: 0 4px 14px var(--accent-glow);
    }
    main {
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.25rem;
      display: grid;
      gap: 1.25rem;
    }
    .tab-panel { display: none; gap: 1.25rem; }
    .tab-panel.active { display: grid; }
    .controls {
      display: grid;
      grid-template-columns: 2fr 1fr 1fr auto auto;
      gap: 0.75rem;
      background: var(--surface);
      backdrop-filter: var(--glass-blur);
      padding: 1rem;
      border: 1px solid var(--border);
      border-radius: 0.6rem;
      align-items: center;
      box-shadow: var(--shadow);
    }
    .controls-inline {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      background: var(--surface);
      backdrop-filter: var(--glass-blur);
      padding: 1rem;
      border: 1px solid var(--border);
      border-radius: 0.6rem;
      align-items: center;
      box-shadow: var(--shadow);
    }
    .controls-inline input[type="search"],
    .controls-inline input[type="text"] {
      flex: 1 1 320px;
    }
    @media (max-width: 820px) {
      .controls { grid-template-columns: 1fr; }
      header { padding: 0.85rem 1rem; }
    }
    input, select, button, textarea {
      padding: 0.55rem 0.75rem;
      border-radius: 0.4rem;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      font-size: 0.9rem;
    }
    button { cursor: pointer; transition: opacity 0.15s ease, border-color 0.15s ease; }
    button:hover { border-color: var(--accent); }
    button.primary {
      background: var(--accent);
      color: #ffffff;
      font-weight: 600;
      border: none;
    }
    button.primary:hover { opacity: 0.92; }
    button.btn-sm {
      padding: 0.3rem 0.6rem;
      font-size: 0.78rem;
      border-radius: 0.35rem;
    }
    button.copy-btn {
      padding: 0.22rem 0.55rem;
      font-size: 0.75rem;
      border-radius: 0.3rem;
      background: var(--surface);
      color: var(--muted);
    }
    button.copy-btn:hover { color: var(--text); border-color: var(--accent); }
    .grid-two {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1.25rem;
    }
    @media (max-width: 900px) {
      .grid-two { grid-template-columns: 1fr; }
    }
    section {
      background: var(--surface);
      backdrop-filter: var(--glass-blur);
      border: 1px solid var(--border);
      border-radius: 0.6rem;
      padding: 1rem;
      box-shadow: var(--shadow);
    }
    section h2 {
      margin: 0 0 0.75rem 0;
      font-size: 1rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.5rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
    }
    .card {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 0.45rem;
      padding: 0.8rem;
      margin-bottom: 0.75rem;
    }
    .card.clickable { cursor: pointer; }
    .card.clickable:hover { border-color: var(--accent); }
    .meta {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      font-size: 0.75rem;
      color: var(--muted);
      margin-bottom: 0.4rem;
      align-items: center;
    }
    .badge {
      padding: 0.1rem 0.45rem;
      border-radius: 0.25rem;
      background: var(--surface-solid);
      border: 1px solid var(--border);
      font-weight: 600;
    }
    .badge.tier-T1 { border-color: var(--ok); color: var(--ok); }
    .badge.tier-T4 { border-color: var(--accent); color: var(--accent); }
    .badge.tier-T3 { border-color: var(--muted); color: var(--text); }
    .badge.tier-T2 { border-color: var(--warn); color: var(--warn); }
    .badge.verified { border-color: var(--ok); color: var(--ok); }
    .badge.pending { border-color: var(--warn); color: var(--warn); }
    .badge.tag-jurisdiction { border-color: var(--accent); color: var(--accent); }
    .badge.tag-stance { border-color: var(--warn); color: var(--warn); }
    .badge.verdict-supported { border-color: var(--ok); color: var(--ok); }
    .badge.verdict-contradicted { border-color: var(--bad); color: var(--bad); }
    .badge.verdict-divergent { border-color: var(--warn); color: var(--warn); }
    .badge.verdict-insufficient_evidence { border-color: var(--muted); color: var(--muted); }
    blockquote {
      margin: 0.5rem 0 0 0;
      padding: 0.45rem 0.75rem;
      border-left: 3px solid var(--accent);
      background: rgba(99, 164, 255, 0.08);
      font-size: 0.85rem;
      color: var(--text);
    }
    .abstain-banner {
      padding: 0.75rem;
      border-radius: 0.4rem;
      border: 1px solid var(--warn);
      background: rgba(251, 191, 36, 0.12);
      color: var(--warn);
      font-size: 0.9rem;
      margin-bottom: 0.75rem;
    }
    .node-list {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-bottom: 0.75rem;
    }
    .node-pill {
      padding: 0.25rem 0.6rem;
      border-radius: 999px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 0.8rem;
      cursor: pointer;
    }
    .node-pill:hover { border-color: var(--accent); color: var(--accent); }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.85rem;
    }
    th, td {
      text-align: left;
      padding: 0.5rem;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--muted); font-weight: 600; }
    pre.entry-body {
      white-space: pre-wrap;
      font-family: inherit;
      font-size: 0.875rem;
      color: var(--text);
      margin: 0.5rem 0 1rem 0;
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .kbd-hint {
      font-size: 0.72rem;
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 0.25rem;
      padding: 0.08rem 0.35rem;
      background: var(--surface-alt);
    }

    /* Qubit Mascot SVG & Animations */
    @keyframes qubitFloat {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-3px); }
    }
    @keyframes qubitPulse {
      0%, 100% { opacity: 0.65; }
      50% { opacity: 1; }
    }
    @keyframes qubitCelebrate {
      0%, 100% { transform: translateY(0) rotate(0deg); }
      25% { transform: translateY(-4px) rotate(-4deg); }
      75% { transform: translateY(-4px) rotate(4deg); }
    }
    .qubit-svg {
      display: block;
      animation: qubitFloat 3.6s ease-in-out infinite;
      transition: filter 0.25s ease, transform 0.25s ease;
    }
    .qubit-svg:hover { transform: scale(1.06); }
    .qubit-svg .lattice-crest { animation: qubitPulse 2.4s ease-in-out infinite; }
    .qubit-svg[data-mood="curious"] { filter: drop-shadow(0 0 8px var(--accent-glow)); }
    .qubit-svg[data-mood="verified"] {
      filter: drop-shadow(0 0 9px rgba(52, 211, 153, 0.45));
    }
    .qubit-svg[data-mood="alert"] {
      filter: drop-shadow(0 0 9px rgba(251, 191, 36, 0.55));
    }
    .qubit-svg[data-mood="celebrating"] {
      animation: qubitCelebrate 0.9s ease-in-out infinite;
      filter: drop-shadow(0 0 10px rgba(52, 211, 153, 0.65));
    }
    .qubit-svg .mood-eye-verified,
    .qubit-svg .mood-eye-alert,
    .qubit-svg .mood-sparkle { display: none; }
    .qubit-svg[data-mood="verified"] .mood-eye-default { display: none; }
    .qubit-svg[data-mood="verified"] .mood-eye-verified { display: inline; }
    .qubit-svg[data-mood="alert"] .mood-eye-default { display: none; }
    .qubit-svg[data-mood="alert"] .mood-eye-alert { display: inline; }
    .qubit-svg[data-mood="celebrating"] .mood-sparkle { display: inline; }

    /* Collapsible Floating Mascot Guide Dock */
    .qubit-dock {
      position: fixed;
      right: 1.25rem;
      bottom: 1.25rem;
      width: 330px;
      max-width: calc(100vw - 2rem);
      background: var(--surface);
      backdrop-filter: var(--glass-blur);
      border: 1px solid var(--border);
      border-radius: 0.85rem;
      box-shadow: var(--shadow);
      z-index: 60;
      overflow: hidden;
    }
    .qubit-dock.collapsed .qubit-dock-body { display: none; }
    .qubit-dock-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.6rem;
      padding: 0.65rem 0.85rem;
      background: var(--surface-alt);
      border-bottom: 1px solid var(--border);
      cursor: pointer;
    }
    .qubit-dock.collapsed .qubit-dock-header { border-bottom: none; }
    .qubit-dock-title {
      display: flex;
      align-items: center;
      gap: 0.55rem;
      font-size: 0.86rem;
      font-weight: 600;
    }
    .qubit-dock-body {
      padding: 0.85rem;
      display: grid;
      gap: 0.65rem;
      font-size: 0.84rem;
    }
    .qubit-dock-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
      justify-content: space-between;
    }

    /* Interactive Spotlight Tour */
    .tour-backdrop {
      position: fixed;
      inset: 0;
      z-index: 90;
      pointer-events: auto;
      display: none;
    }
    .tour-backdrop.active { display: block; }
    .tour-spotlight {
      position: fixed;
      border-radius: 0.65rem;
      border: 2px solid var(--accent);
      box-shadow: 0 0 0 9999px rgba(4, 8, 20, 0.72), 0 0 24px var(--accent-glow);
      transition: all 0.25s ease;
      pointer-events: none;
      z-index: 91;
    }
    .tour-popover {
      position: fixed;
      z-index: 95;
      width: 360px;
      max-width: calc(100vw - 2rem);
      background: var(--surface-solid);
      border: 1px solid var(--accent);
      border-radius: 0.8rem;
      padding: 1rem;
      box-shadow: var(--shadow);
      display: grid;
      gap: 0.7rem;
    }
    .tour-dots {
      display: flex;
      gap: 0.35rem;
      align-items: center;
    }
    .tour-dot {
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: var(--border);
    }
    .tour-dot.active { background: var(--accent); width: 18px; }
    .tour-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      flex-wrap: wrap;
    }
    @media (max-width: 600px) {
      .qubit-dock { right: 0.75rem; bottom: 0.75rem; width: calc(100vw - 1.5rem); }
      .tour-popover { left: 1rem !important; right: 1rem !important; width: auto; }
    }
  </style>
</head>
<body>
  <header>
    <div class="header-brand">
      <svg
        id="qubit-header-svg"
        class="qubit-svg"
        data-mascot="qubit"
        data-mood="curious"
        width="44"
        height="44"
        viewBox="0 0 64 64"
        role="img"
        aria-label="Qubit the Lattice Owl mascot"
      >
        <defs>
          <linearGradient id="qubitGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#63a4ff" />
            <stop offset="100%" stop-color="#34d399" />
          </linearGradient>
        </defs>
        <ellipse cx="32" cy="36" rx="20" ry="21" fill="#182342" stroke="url(#qubitGrad)"
          stroke-width="2.4" />
        <polygon points="15,21 22,9 26,20" fill="#182342" stroke="#63a4ff" stroke-width="2" />
        <polygon points="49,21 42,9 38,20" fill="#182342" stroke="#63a4ff" stroke-width="2" />
        <g class="lattice-crest" stroke="#34d399" stroke-width="1.3" fill="none">
          <polygon points="32,12 38,17 32,22 26,17" />
          <circle cx="32" cy="12" r="1.5" fill="#63a4ff" />
          <circle cx="38" cy="17" r="1.5" fill="#34d399" />
          <circle cx="26" cy="17" r="1.5" fill="#34d399" />
        </g>
        <circle cx="24" cy="32" r="6.5" fill="#0b1020" stroke="#63a4ff" stroke-width="1.6" />
        <circle cx="40" cy="32" r="6.5" fill="#0b1020" stroke="#63a4ff" stroke-width="1.6" />
        <g class="mood-eye-default" fill="#e8eef9">
          <circle cx="24.5" cy="32" r="2.6" />
          <circle cx="40.5" cy="32" r="2.6" />
        </g>
        <g class="mood-eye-verified" stroke="#34d399" stroke-width="2.2" fill="none"
          stroke-linecap="round">
          <path d="M21 32.5 Q24 29 27 32.5" />
          <path d="M37 32.5 Q40 29 43 32.5" />
        </g>
        <g class="mood-eye-alert" fill="#fbbf24">
          <circle cx="24" cy="32" r="3.4" />
          <circle cx="40" cy="32" r="3.4" />
        </g>
        <polygon points="32,36 29,41 35,41" fill="#fbbf24" />
        <path d="M16 40 Q22 48 32 48 Q42 48 48 40" fill="none" stroke="#63a4ff"
          stroke-width="1.5" opacity="0.55" />
        <g class="mood-sparkle" fill="#fbbf24">
          <circle cx="10" cy="14" r="2" />
          <circle cx="54" cy="14" r="2" />
          <circle cx="55" cy="46" r="1.6" />
        </g>
      </svg>
      <div>
        <h1>PQC Curated Knowledge Base Explorer</h1>
        <div class="subtitle">
          Provenance-backed Post-Quantum Cryptography standards, algorithms, and migration
          intelligence
        </div>
      </div>
    </div>
    <div class="header-right">
      <div id="health-bar" class="health-bar">
        <span class="pill">Loading KB status...</span>
      </div>
      <div class="header-actions">
        <button type="button" id="tour-replay-btn" class="btn-sm" onclick="startTour(0)">
          Replay Tour
        </button>
        <button type="button" id="theme-toggle-btn" class="btn-sm" onclick="toggleTheme()">
          Light Mode
        </button>
        <span class="kbd-hint" title="Shortcuts: / focus, ? tour, Esc close">/ ?</span>
      </div>
    </div>
  </header>

  <nav class="tabs" role="tablist">
    <button class="tab-btn active" data-tab="search" onclick="switchTab('search')">
      Grounded Search
    </button>
    <button class="tab-btn" data-tab="verify" onclick="switchTab('verify')">
      Claim Verifier
    </button>
    <button class="tab-btn" data-tab="entries" onclick="switchTab('entries')">
      Entries &amp; Citations
    </button>
    <button class="tab-btn" data-tab="lineage" onclick="switchTab('lineage')">
      Lineage Graph
    </button>
    <button class="tab-btn" data-tab="cbom" onclick="switchTab('cbom')">
      CBOM Readiness
    </button>
    <button class="tab-btn" data-tab="ask" onclick="switchTab('ask')">
      Grounded Q&amp;A
    </button>
  </nav>

  <main>
    <div id="tab-search" class="tab-panel active">
      <form id="search-form" class="controls">
        <input
          id="search-input"
          type="search"
          placeholder="Search PQC claims & entries (e.g. ML-KEM-768, FIPS 204, CNSA 2.0)..."
        />
        <select id="domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
        <label style="font-size: 0.85rem; display: flex; gap: 0.35rem; align-items: center;">
          <input id="superseded-toggle" type="checkbox" /> Include superseded
        </label>
        <button type="submit" class="primary">Search</button>
      </form>

      <section id="search-results-section">
        <h2>
          <span>Grounded Search Results</span>
          <button type="button" class="btn-sm" onclick="tryTabExample('search')">
            Try Example
          </button>
        </h2>
        <div id="search-results" class="subtitle">
          Enter a query above to run tier-weighted grounded search with abstention.
        </div>
      </section>
    </div>

    <div id="tab-verify" class="tab-panel">
      <form id="verify-form" class="controls-inline">
        <input
          id="verify-input"
          type="search"
          placeholder="Enter a PQC claim to verify (e.g. FIPS 203 standardizes ML-KEM-768)..."
        />
        <button type="submit" class="primary">Verify Claim</button>
      </form>
      <section>
        <h2>
          <span>Claim Verification Verdict</span>
          <span style="display:flex; gap:0.4rem;">
            <button type="button" class="btn-sm" onclick="tryTabExample('verify')">
              Try Example
            </button>
            <button type="button" id="copy-verify-btn" class="copy-btn"
              onclick="copyStored('verify', this)">
              Copy JSON
            </button>
          </span>
        </h2>
        <div id="verify-results" class="subtitle">
          Submit a claim to check supporting, contradicting, and jurisdictionally divergent
          evidence.
        </div>
      </section>
    </div>

    <div id="tab-entries" class="tab-panel">
      <div class="controls-inline">
        <select id="entries-domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="entries-tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
        <button type="button" class="btn-sm" onclick="tryTabExample('entries')">
          Try Example
        </button>
      </div>
      <div class="grid-two">
        <section>
          <h2>Curated KB Entries</h2>
          <div id="entries-list">Loading entries...</div>
        </section>
        <section>
          <h2>Entry &amp; Grounded Claims Inspector</h2>
          <div id="entry-detail" class="subtitle">
            Select an entry to inspect its full text, atomic claims, and quote verification status.
          </div>
        </section>
      </div>
    </div>

    <div id="tab-lineage" class="tab-panel">
      <form id="lineage-form" class="controls-inline">
        <input
          id="lineage-entity-input"
          type="search"
          placeholder="Trace entity (e.g. nist-fips-203-ml-kem) or blank for full graph..."
        />
        <label style="font-size:0.85rem; display:flex; align-items:center; gap:0.4rem;">
          Depth
          <input
            id="lineage-depth-input"
            type="number"
            min="0"
            max="10"
            value="3"
            style="width:72px;"
          />
        </label>
        <button type="submit" class="primary">Trace Lineage</button>
        <button type="button" class="btn-sm" onclick="tryTabExample('lineage')">
          Try Example
        </button>
      </form>
      <section>
        <h2>Lineage &amp; Dependency Graph</h2>
        <div id="lineage-nodes" class="node-list"></div>
        <div style="overflow-x: auto;">
          <table>
            <thead>
              <tr>
                <th>Source</th>
                <th>Relation</th>
                <th>Target</th>
                <th>Entry ID</th>
                <th>As Of</th>
              </tr>
            </thead>
            <tbody id="graph-tbody">
              <tr><td colspan="5">Loading graph...</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <div id="tab-cbom" class="tab-panel">
      <div class="controls-inline">
        <select id="cbom-profile">
          <option value="nist_ir_8547">NIST IR 8547</option>
          <option value="nsa_cnsa_2_0">NSA CNSA 2.0</option>
          <option value="eu_bsi_hybrid">EU BSI / ANSSI Hybrid</option>
          <option value="in_rbi_readiness">India RBI / CERT-In Readiness</option>
        </select>
        <button type="button" id="cbom-sample-btn" onclick="loadSampleCBOM()">
          Load Sample CycloneDX 1.6 CBOM
        </button>
        <button type="button" class="primary" onclick="runCBOMAnalysis()">
          Analyze CBOM
        </button>
        <button type="button" id="cbom-roadmap-btn" onclick="runCBOMRoadmap()">
          Generate 2026-2035 Roadmap
        </button>
      </div>
      <section>
        <h2>CycloneDX 1.6+ CBOM JSON Input</h2>
        <textarea
          id="cbom-input"
          rows="10"
          style="width:100%; font-family:monospace; font-size:0.85rem;"
          placeholder="Paste a CycloneDX 1.6+ CBOM JSON object or click Load Sample..."
        ></textarea>
      </section>
      <section>
        <h2>CBOM PQC Readiness Report</h2>
        <div id="cbom-results" class="subtitle">
          Load a sample or paste a CycloneDX 1.6+ CBOM JSON and click Analyze CBOM.
        </div>
      </section>
      <section>
        <h2>
          <span>2026-2035 Migration Roadmap</span>
          <button type="button" id="copy-roadmap-btn" class="copy-btn"
            onclick="copyStored('roadmap', this)">
            Copy Markdown
          </button>
        </h2>
        <div id="cbom-roadmap-results" class="subtitle">
          Click Generate 2026-2035 Roadmap to view phased migration milestones.
        </div>
      </section>
    </div>

    <div id="tab-ask" class="tab-panel">
      <form id="ask-form" class="controls-inline">
        <input
          id="ask-input"
          type="search"
          placeholder="Ask a PQC question (e.g. Does NSA CNSA 2.0 allow hybrid key exchange?)..."
        />
        <select id="ask-domain-filter">
          <option value="">All Domains</option>
          <option value="standards">standards</option>
          <option value="algorithms">algorithms</option>
          <option value="implementations">implementations</option>
          <option value="vulnerabilities">vulnerabilities</option>
          <option value="compliance">compliance</option>
          <option value="migration">migration</option>
        </select>
        <select id="ask-tier-filter">
          <option value="">All Tiers</option>
          <option value="T1">T1 (Standards / Regulators)</option>
          <option value="T4">T4 (Peer-Reviewed)</option>
          <option value="T3">T3 (OSS Libraries / Advisories)</option>
          <option value="T2">T2 (Preprints / Blogs)</option>
        </select>
        <button type="submit" class="primary">Ask</button>
        <button type="button" class="btn-sm" onclick="tryTabExample('ask')">
          Try Example
        </button>
      </form>
      <section>
        <h2>
          <span>Grounded Answer &amp; Citations</span>
          <button type="button" id="copy-ask-btn" class="copy-btn"
            onclick="copyStored('ask', this)">
            Copy Answer
          </button>
        </h2>
        <div id="ask-results" class="subtitle">
          Ask a question above to get a citation-grounded answer or fail-closed abstention.
        </div>
      </section>
    </div>
  </main>

  <!-- Collapsible Floating Mascot Guide Dock -->
  <aside id="qubit-dock" class="qubit-dock" aria-label="Qubit Guide Dock">
    <div class="qubit-dock-header" onclick="toggleDock()">
      <div class="qubit-dock-title">
        <svg
          id="qubit-dock-svg"
          class="qubit-svg"
          data-mascot="qubit"
          data-mood="curious"
          width="28"
          height="28"
          viewBox="0 0 64 64"
          aria-hidden="true"
        >
          <ellipse cx="32" cy="36" rx="20" ry="21" fill="#182342" stroke="#63a4ff"
            stroke-width="2.6" />
          <polygon points="15,21 22,9 26,20" fill="#182342" stroke="#63a4ff" stroke-width="2" />
          <polygon points="49,21 42,9 38,20" fill="#182342" stroke="#63a4ff" stroke-width="2" />
          <polygon class="lattice-crest" points="32,12 38,17 32,22 26,17" fill="none"
            stroke="#34d399" stroke-width="1.8" />
          <circle cx="24" cy="32" r="6" fill="#0b1020" stroke="#63a4ff" stroke-width="1.6" />
          <circle cx="40" cy="32" r="6" fill="#0b1020" stroke="#63a4ff" stroke-width="1.6" />
          <g class="mood-eye-default" fill="#e8eef9">
            <circle cx="24.5" cy="32" r="2.4" />
            <circle cx="40.5" cy="32" r="2.4" />
          </g>
          <g class="mood-eye-verified" stroke="#34d399" stroke-width="2.2" fill="none">
            <path d="M21 32.5 Q24 29 27 32.5" />
            <path d="M37 32.5 Q40 29 43 32.5" />
          </g>
          <g class="mood-eye-alert" fill="#fbbf24">
            <circle cx="24" cy="32" r="3.2" />
            <circle cx="40" cy="32" r="3.2" />
          </g>
          <polygon points="32,36 29,41 35,41" fill="#fbbf24" />
          <g class="mood-sparkle" fill="#fbbf24">
            <circle cx="10" cy="14" r="2.2" />
            <circle cx="54" cy="14" r="2.2" />
          </g>
        </svg>
        <span>Qubit Guide</span>
        <span id="qubit-mood-badge" class="badge">curious</span>
      </div>
      <button type="button" id="dock-toggle-btn" class="btn-sm"
        onclick="event.stopPropagation(); toggleDock();">
        Hide
      </button>
    </div>
    <div class="qubit-dock-body">
      <div id="qubit-caption" class="subtitle">
        Ready to explore provenance-backed PQC standards and claims.
      </div>
      <div id="qubit-tab-tip" style="font-size:0.82rem;"></div>
      <div class="qubit-dock-actions">
        <button type="button" id="dock-try-btn" class="primary btn-sm"
          onclick="tryActiveTabExample()">
          Try Example
        </button>
        <button type="button" class="btn-sm" onclick="startTour(0)">
          Start Tour
        </button>
      </div>
    </div>
  </aside>

  <!-- First-Visit Interactive Spotlight Tour -->
  <div id="tour-backdrop" class="tour-backdrop" role="dialog" aria-modal="true"
    aria-label="Explorer Spotlight Tour">
    <div id="tour-spotlight" class="tour-spotlight"></div>
    <div id="tour-popover" class="tour-popover">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <strong id="tour-title" style="font-size:0.98rem;">Welcome to PQC Explorer</strong>
        <span id="tour-counter" class="badge">1 / 7</span>
      </div>
      <div id="tour-body" class="subtitle" style="color:var(--text);"></div>
      <div class="tour-footer">
        <div id="tour-dots" class="tour-dots"></div>
        <div style="display:flex; gap:0.4rem;">
          <button type="button" id="tour-skip-btn" class="btn-sm" onclick="closeTour(true)">
            Skip Tour
          </button>
          <button type="button" id="tour-back-btn" class="btn-sm" onclick="prevTourStep()">
            Back
          </button>
          <button type="button" id="tour-next-btn" class="primary btn-sm"
            onclick="nextTourStep()">
            Next
          </button>
        </div>
      </div>
    </div>
  </div>

  <script>
    const TOUR_KEY = "pqc_kb_tour_seen_v1";
    const THEME_KEY = "pqc_kb_theme_v1";
    let activeTab = "search";
    let tourIndex = 0;
    const copyStore = { verify: "", ask: "", roadmap: "" };

    function safeStorageGet(key) {
      try { return window.localStorage.getItem(key); } catch (e) { return null; }
    }
    function safeStorageSet(key, val) {
      try { window.localStorage.setItem(key, val); } catch (e) {}
    }

    function applyTheme(theme) {
      const next = theme === "light" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      const btn = document.getElementById("theme-toggle-btn");
      if (btn) btn.textContent = next === "dark" ? "Light Mode" : "Dark Mode";
      safeStorageSet(THEME_KEY, next);
    }

    function toggleTheme() {
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(cur === "dark" ? "light" : "dark");
    }

    function setQubitMood(mood, caption) {
      const valid = ["curious", "verified", "alert", "celebrating"];
      const m = valid.includes(mood) ? mood : "curious";
      document.querySelectorAll('[data-mascot="qubit"]').forEach(el => {
        el.setAttribute("data-mood", m);
      });
      const badge = document.getElementById("qubit-mood-badge");
      if (badge) {
        badge.textContent = m;
        badge.className = "badge " + (
          m === "verified" || m === "celebrating" ? "verified" : (m === "alert" ? "pending" : "")
        );
      }
      if (caption) {
        const cap = document.getElementById("qubit-caption");
        if (cap) cap.textContent = caption;
      }
    }

    const TAB_TIPS = {
      search: "RRF + T1-T4 tier-weighted search with fail-closed abstention.",
      verify: "Check claims for supporting, contradicting, or regional policy divergence.",
      entries: "Inspect curated KB entries, atomic claims, and verbatim quote spans.",
      lineage: "Trace standard dependencies, supersessions, and algorithm lineage.",
      cbom: "Analyze CycloneDX 1.6 CBOMs and generate a 2026-2035 migration roadmap.",
      ask: "Extractive grounded Q&A with clickable claim citations or abstention."
    };

    function escapeHtml(str) {
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    async function copyText(text, btn) {
      if (!text) return;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        if (btn) {
          const orig = btn.textContent;
          btn.textContent = "Copied!";
          setTimeout(() => { btn.textContent = orig; }, 1500);
        }
      } catch (e) {}
    }

    function copyStored(key, btn) {
      copyText(copyStore[key] || "", btn);
    }

    function switchTab(tabName) {
      activeTab = tabName;
      document.querySelectorAll(".tab-btn").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.tab === tabName);
      });
      document.querySelectorAll(".tab-panel").forEach(panel => {
        panel.classList.toggle("active", panel.id === `tab-${tabName}`);
      });
      const tip = document.getElementById("qubit-tab-tip");
      if (tip) tip.textContent = TAB_TIPS[tabName] || "";
    }

    function toggleDock(forceCollapse) {
      const dock = document.getElementById("qubit-dock");
      const btn = document.getElementById("dock-toggle-btn");
      if (!dock) return;
      const collapse = typeof forceCollapse === "boolean"
        ? forceCollapse
        : !dock.classList.contains("collapsed");
      dock.classList.toggle("collapsed", collapse);
      if (btn) btn.textContent = collapse ? "Guide" : "Hide";
    }

    async function tryTabExample(tabName) {
      switchTab(tabName);
      if (tabName === "search") {
        document.getElementById("search-input").value = "ML-KEM";
        await runSearch();
      } else if (tabName === "ask") {
        document.getElementById("ask-input").value =
          "What are the NIST IR 8547 transition deadlines?";
        await runAsk();
      } else if (tabName === "verify") {
        document.getElementById("verify-input").value =
          "PQC Key Establishment hybrid policy";
        await runVerify();
      } else if (tabName === "entries") {
        await openEntry("nist-fips-203-ml-kem");
      } else if (tabName === "lineage") {
        await traceEntity("nist-fips-203-ml-kem");
      } else if (tabName === "cbom") {
        loadSampleCBOM();
        await runCBOMAnalysis();
        await runCBOMRoadmap();
      }
    }

    function tryActiveTabExample() {
      tryTabExample(activeTab);
    }

    function tierBadge(tier, score) {
      const t = escapeHtml(tier);
      const label = score !== undefined && score !== null ? `${t} (${escapeHtml(score)})` : t;
      return `<span class="badge tier-${t}">${label}</span>`;
    }

    function verificationBadge(verified) {
      return verified
        ? '<span class="badge verified">quote_verified: true</span>'
        : '<span class="badge pending">quote_verified: false (pending)</span>';
    }

    function jurisdictionAndStanceBadges(item) {
      const parts = [];
      if (item.jurisdiction) {
        const jur = escapeHtml(item.jurisdiction);
        parts.push(`<span class="badge tag-jurisdiction">jurisdiction: ${jur}</span>`);
      }
      if (item.stance) {
        parts.push(`<span class="badge tag-stance">stance: ${escapeHtml(item.stance)}</span>`);
      }
      return parts.join("");
    }

    async function loadHealth() {
      const bar = document.getElementById("health-bar");
      try {
        const [hRes, mRes] = await Promise.all([
          fetch("/api/health"),
          fetch("/api/manifest").catch(() => null)
        ]);
        const data = await hRes.json();
        const statusClass = data.valid ? "ok" : "warn";
        const pills = [
          `<span class="pill ${statusClass}">valid: ${escapeHtml(data.valid)}</span>`,
          `<span class="pill">entries: ${escapeHtml(data.entries)}</span>`,
          `<span class="pill">claims: ${escapeHtml(data.claims)}</span>`,
          `<span class="pill">edges: ${escapeHtml(data.edges)}</span>`,
          `<span class="pill">sources: ${escapeHtml(data.sources)}</span>`
        ];
        let manifestOk = true;
        if (mRes && mRes.ok) {
          const mData = await mRes.json();
          const verif = mData.verification || {};
          const mf = mData.manifest || {};
          manifestOk = Boolean(verif.ok);
          const shortSha = String(mf.root_sha256 || "").slice(0, 8);
          const mLabel = manifestOk ? `manifest: verified (${shortSha})` : "manifest: unverified";
          pills.push(`<span class="pill ${manifestOk ? "ok" : "warn"}">${mLabel}</span>`);
        }
        bar.innerHTML = pills.join("");
        if (data.valid && manifestOk) {
          setQubitMood("verified", "KB health & cryptographic manifest verified.");
        } else {
          setQubitMood("alert", "KB validation or manifest check needs attention.");
        }
      } catch (err) {
        bar.innerHTML = '<span class="pill warn">Failed to load /api/health</span>';
        setQubitMood("alert", "Unable to reach /api/health.");
      }
    }

    async function loadEntries() {
      const domain = document.getElementById("entries-domain-filter").value;
      const tier = document.getElementById("entries-tier-filter").value;
      const params = new URLSearchParams();
      if (domain) params.set("domain", domain);
      if (tier) params.set("tier", tier);
      const url = "/api/entries" + (params.toString() ? `?${params.toString()}` : "");
      const container = document.getElementById("entries-list");
      try {
        const res = await fetch(url);
        const entries = await res.json();
        if (!entries.length) {
          container.innerHTML =
            '<div class="subtitle">No entries match the selected filters.</div>';
          return;
        }
        container.innerHTML = entries.map(item => {
          const fm = item.frontmatter;
          return `
            <div class="card clickable" onclick="openEntry('${escapeHtml(fm.id)}')">
              <div class="meta">
                ${tierBadge(fm.credibility_tier, fm.credibility_score)}
                <span class="badge">${escapeHtml(fm.domain)}</span>
                <span class="badge">${escapeHtml(fm.status)}</span>
                <span>as_of ${escapeHtml(fm.as_of)}</span>
              </div>
              <strong>${escapeHtml(fm.title)}</strong>
              <p style="margin:0.4rem 0 0 0; font-size:0.85rem; color:var(--muted);">
                ${escapeHtml(item.body_excerpt)}
              </p>
            </div>
          `;
        }).join("");
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error loading entries.</div>';
        setQubitMood("alert", "Error loading KB entries.");
      }
    }

    async function openEntry(entryId) {
      switchTab("entries");
      await loadEntryDetail(entryId);
    }

    async function loadEntryDetail(entryId) {
      const container = document.getElementById("entry-detail");
      container.innerHTML = '<div class="subtitle">Loading entry...</div>';
      setQubitMood("curious", `Inspecting ${entryId}...`);
      try {
        const res = await fetch(`/api/entries/${encodeURIComponent(entryId)}`);
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Entry not found: ${escapeHtml(entryId)}</div>`;
          setQubitMood("alert", `Entry not found: ${entryId}`);
          return;
        }
        const data = await res.json();
        const fm = data.frontmatter;
        const claimsHtml = data.claims.length
          ? data.claims.map((c, idx) => {
              const citeTxt = `${c.claim_text} — "${c.quote_span}" (${c.source_url})`;
              return `
                <div class="card">
                  <div class="meta">
                    <span class="badge">${escapeHtml(c.claim_id)}</span>
                    ${tierBadge(c.credibility_tier)}
                    ${verificationBadge(c.quote_verified)}
                    ${jurisdictionAndStanceBadges(c)}
                    <button type="button" class="copy-btn" data-cite-idx="${idx}"
                      onclick="copyText(this.dataset.cite, this)"
                      data-cite="${escapeHtml(citeTxt)}">Copy Citation</button>
                  </div>
                  <div>${escapeHtml(c.claim_text)}</div>
                  <blockquote>${escapeHtml(c.quote_span)}</blockquote>
                  <div class="meta" style="margin-top:0.4rem;">
                    <a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer">
                      ${escapeHtml(c.source_url)}
                    </a>
                  </div>
                </div>
              `;
            }).join("")
          : '<div class="subtitle">No atomic claims linked to this entry.</div>';

        container.innerHTML = `
          <div class="meta">
            <span class="badge">${escapeHtml(fm.id)}</span>
            ${tierBadge(fm.credibility_tier, fm.credibility_score)}
            <span class="badge">${escapeHtml(fm.domain)}</span>
            <span class="badge">${escapeHtml(fm.status)}</span>
          </div>
          <h3 style="margin:0.25rem 0 0.5rem 0;">${escapeHtml(fm.title)}</h3>
          <pre class="entry-body">${escapeHtml(data.body)}</pre>
          <h4 style="margin:0.75rem 0 0.5rem 0;">Atomic Claims (${data.claims.length})</h4>
          ${claimsHtml}
        `;
        setQubitMood("verified", `Loaded ${fm.id} with ${data.claims.length} atomic claims.`);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error loading entry detail.</div>';
        setQubitMood("alert", "Error loading entry detail.");
      }
    }

    async function runSearch(event) {
      if (event) event.preventDefault();
      const q = document.getElementById("search-input").value.trim();
      const container = document.getElementById("search-results");
      if (!q) {
        container.innerHTML =
          '<div class="subtitle">Enter a query above to run tier-weighted grounded search.</div>';
        return;
      }
      setQubitMood("curious", `Searching KB for "${q}"...`);
      const params = new URLSearchParams({ q });
      const domain = document.getElementById("domain-filter").value;
      const tier = document.getElementById("tier-filter").value;
      const includeSuperseded = document.getElementById("superseded-toggle").checked;
      if (domain) params.set("domain", domain);
      if (tier) params.set("min_tier", tier);
      if (includeSuperseded) params.set("include_superseded", "true");

      try {
        const res = await fetch(`/api/search?${params.toString()}`);
        const data = await res.json();
        if (data.abstain) {
          const reason = escapeHtml(data.abstain_reason || "No grounded results met threshold.");
          container.innerHTML = `<div class="abstain-banner">Abstained: ${reason}</div>`;
          setQubitMood("alert", "Search abstained: insufficient grounded evidence.");
          return;
        }
        const warningsHtml = (data.supersession_warnings || []).map(
          w => `<div class="abstain-banner">${escapeHtml(w)}</div>`
        ).join("");
        const resultsHtml = data.results.map(r => {
          const citeTxt = `${r.title} (${r.entry_id}): ${r.quote_span || r.snippet}`;
          return `
            <div class="card clickable" onclick="openEntry('${escapeHtml(r.entry_id)}')">
              <div class="meta">
                <span class="badge">${escapeHtml(r.kind)}</span>
                ${tierBadge(r.credibility_tier, r.credibility_score)}
                <span class="badge">${escapeHtml(r.domain)}</span>
                <span class="badge">${escapeHtml(r.status)}</span>
                <span class="badge">score: ${escapeHtml(r.score)}</span>
                ${verificationBadge(r.quote_verified)}
                ${jurisdictionAndStanceBadges(r)}
                <span>as_of ${escapeHtml(r.as_of)}</span>
                <button type="button" class="copy-btn"
                  onclick="event.stopPropagation(); copyText(this.dataset.cite, this)"
                  data-cite="${escapeHtml(citeTxt)}">Copy Citation</button>
              </div>
              <strong>${escapeHtml(r.title)}</strong>
              <div style="margin-top:0.35rem;">${escapeHtml(r.snippet)}</div>
              ${r.quote_span ? `<blockquote>${escapeHtml(r.quote_span)}</blockquote>` : ""}
              ${r.source_url ? `
                <div class="meta" style="margin-top:0.4rem;">
                  <a href="${escapeHtml(r.source_url)}" target="_blank" rel="noopener noreferrer"
                    onclick="event.stopPropagation();">
                    ${escapeHtml(r.source_url)}
                  </a>
                </div>
              ` : ""}
            </div>
          `;
        }).join("");
        container.innerHTML = warningsHtml + resultsHtml;
        setQubitMood("verified", `Found ${data.results.length} grounded results.`);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error running search.</div>';
        setQubitMood("alert", "Search request failed.");
      }
    }

    function renderClaimGroup(title, claims) {
      if (!claims || !claims.length) return "";
      const cards = claims.map(c => {
        const citeTxt = `${c.claim_text} — "${c.quote_span}" (${c.source_url})`;
        return `
          <div class="card clickable" onclick="openEntry('${escapeHtml(c.entry_id)}')">
            <div class="meta">
              <span class="badge">${escapeHtml(c.claim_id)}</span>
              ${tierBadge(c.credibility_tier)}
              ${verificationBadge(c.quote_verified)}
              ${jurisdictionAndStanceBadges(c)}
              <span>as_of ${escapeHtml(c.as_of)}</span>
              <button type="button" class="copy-btn"
                onclick="event.stopPropagation(); copyText(this.dataset.cite, this)"
                data-cite="${escapeHtml(citeTxt)}">Copy Citation</button>
            </div>
            <div>${escapeHtml(c.claim_text)}</div>
            <blockquote>${escapeHtml(c.quote_span)}</blockquote>
            <div class="meta" style="margin-top:0.4rem;">
              <a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener noreferrer"
                onclick="event.stopPropagation();">
                ${escapeHtml(c.source_url)}
              </a>
            </div>
          </div>
        `;
      }).join("");
      return (
        `<h3 style="margin:0.9rem 0 0.5rem 0;">` +
        `${escapeHtml(title)} (${claims.length})</h3>${cards}`
      );
    }

    async function runVerify(event) {
      if (event) event.preventDefault();
      const claim = document.getElementById("verify-input").value.trim();
      const container = document.getElementById("verify-results");
      if (!claim) {
        container.innerHTML = '<div class="subtitle">Enter a claim above to verify it.</div>';
        return;
      }
      setQubitMood("curious", "Checking claim against atomic provenance...");
      container.innerHTML = '<div class="subtitle">Verifying claim...</div>';
      try {
        const res = await fetch(`/api/verify?claim=${encodeURIComponent(claim)}`);
        const data = await res.json();
        copyStore.verify = JSON.stringify(data, null, 2);
        const verdict = escapeHtml(data.verdict);
        container.innerHTML = `
          <div class="meta" style="margin-bottom:0.75rem;">
            <span class="badge verdict-${verdict}">verdict: ${verdict}</span>
            <span>${escapeHtml(data.summary)}</span>
          </div>
          ${renderClaimGroup("Supporting Claims", data.supporting_claims)}
          ${renderClaimGroup("Contradicting Claims", data.contradicting_claims)}
          ${renderClaimGroup("Divergent Claims", data.divergent_claims)}
        `;
        if (data.verdict === "supported") {
          setQubitMood("verified", "Claim supported by grounded KB claims.");
        } else {
          setQubitMood("alert", `Verdict: ${data.verdict} — inspect regional or policy stance.`);
        }
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error verifying claim.</div>';
        setQubitMood("alert", "Claim verification failed.");
      }
    }

    async function traceEntity(entityId) {
      document.getElementById("lineage-entity-input").value = entityId;
      await loadLineage();
    }

    async function loadLineage(event) {
      if (event) event.preventDefault();
      const entity = document.getElementById("lineage-entity-input").value.trim();
      const depth = document.getElementById("lineage-depth-input").value || "3";
      const nodesDiv = document.getElementById("lineage-nodes");
      const tbody = document.getElementById("graph-tbody");
      if (entity) setQubitMood("curious", `Tracing lineage for ${entity}...`);
      try {
        const url = entity
          ? `/api/lineage/${encodeURIComponent(entity)}?depth=${encodeURIComponent(depth)}`
          : "/api/graph";
        const res = await fetch(url);
        const data = await res.json();
        if (data.nodes && data.nodes.length) {
          nodesDiv.innerHTML = data.nodes.map(n => `
            <span class="node-pill" onclick="traceEntity('${escapeHtml(n)}')">
              ${escapeHtml(n)}
            </span>
          `).join("");
        } else {
          nodesDiv.innerHTML = "";
        }
        const edges = data.edges || [];
        if (!edges.length) {
          tbody.innerHTML = '<tr><td colspan="5">No matching edges.</td></tr>';
          return;
        }
        tbody.innerHTML = edges.map(e => `
          <tr>
            <td>
              <a href="#" onclick="traceEntity('${escapeHtml(e.source)}'); return false;">
                ${escapeHtml(e.source)}
              </a>
            </td>
            <td><span class="badge">${escapeHtml(e.relation)}</span></td>
            <td>
              <a href="#" onclick="traceEntity('${escapeHtml(e.target)}'); return false;">
                ${escapeHtml(e.target)}
              </a>
            </td>
            <td>
              <a href="#" onclick="openEntry('${escapeHtml(e.entry_id)}'); return false;">
                ${escapeHtml(e.entry_id)}
              </a>
            </td>
            <td>${escapeHtml(e.as_of)}</td>
          </tr>
        `).join("");
        if (entity) setQubitMood("verified", `Traced ${edges.length} lineage edges.`);
      } catch (err) {
        tbody.innerHTML = '<tr><td colspan="5">Error loading lineage graph.</td></tr>';
        setQubitMood("alert", "Error loading lineage graph.");
      }
    }

    document.getElementById("search-form").addEventListener("submit", runSearch);
    document.getElementById("verify-form").addEventListener("submit", runVerify);
    document.getElementById("lineage-form").addEventListener("submit", loadLineage);
    document.getElementById("ask-form").addEventListener("submit", runAsk);
    document.getElementById("entries-domain-filter").addEventListener("change", loadEntries);
    document.getElementById("entries-tier-filter").addEventListener("change", loadEntries);

    async function runAsk(event) {
      if (event) event.preventDefault();
      const question = document.getElementById("ask-input").value.trim();
      const domain = document.getElementById("ask-domain-filter").value || null;
      const min_tier = document.getElementById("ask-tier-filter").value || null;
      const container = document.getElementById("ask-results");
      if (!question) {
        container.innerHTML =
          '<div class="subtitle">Enter a question above to run Grounded Q&amp;A.</div>';
        return;
      }
      setQubitMood("curious", "Synthesizing extractive grounded answer...");
      container.innerHTML = '<div class="subtitle">Answering with grounded claims...</div>';
      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, domain, min_tier })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Grounded Q&amp;A failed (HTTP ${res.status}).</div>`;
          setQubitMood("alert", "Grounded Q&A request failed.");
          return;
        }
        const data = await res.json();
        if (data.abstain) {
          const reason = escapeHtml(data.abstain_reason || "No grounded claims matched.");
          container.innerHTML = `<div class="abstain-banner">Abstained: ${reason}</div>`;
          copyStore.ask = "";
          setQubitMood("alert", "Q&A abstained: no grounded claims met threshold.");
          return;
        }
        copyStore.ask = data.answer || "";
        const divHtml = (data.divergences_noted || []).map(
          d => `<div class="abstain-banner">Divergence: ${escapeHtml(d)}</div>`
        ).join("");
        const citations = data.citations || [];
        const citLinks = citations.map(c => {
          const cid = escapeHtml(c.claim_id);
          const eid = escapeHtml(c.entry_id);
          return (
            `<a href="#" class="badge" onclick="openEntry('${eid}'); return false;">` +
            `[${cid}]</a>`
          );
        }).join(" ");
        const citCards = renderClaimGroup("Cited Grounded Claims", citations);
        container.innerHTML = `
          ${divHtml}
          <div class="card">
            <div class="meta">
              <span class="badge verified">mode: ${escapeHtml(data.mode)}</span>
              ${citLinks}
            </div>
            <div style="white-space:pre-wrap;">${escapeHtml(data.answer)}</div>
          </div>
          ${citCards}
        `;
        setQubitMood("verified", `Answered with ${citations.length} grounded citations.`);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error running Grounded Q&amp;A.</div>';
        setQubitMood("alert", "Error running Grounded Q&A.");
      }
    }

    function loadSampleCBOM() {
      const sample = {
        bomFormat: "CycloneDX",
        specVersion: "1.6",
        version: 1,
        components: [
          {
            type: "cryptographic-asset",
            "bom-ref": "tls-server-cert",
            name: "RSA-2048",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "pke", parameterSetIdentifier: "2048" }
            }
          },
          {
            type: "cryptographic-asset",
            "bom-ref": "tls-kex",
            name: "X25519MLKEM768",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "kem" }
            }
          },
          {
            type: "cryptographic-asset",
            "bom-ref": "data-at-rest",
            name: "AES-256-GCM",
            cryptoProperties: {
              assetType: "algorithm",
              algorithmProperties: { primitive: "ae", parameterSetIdentifier: "256" }
            }
          }
        ]
      };
      document.getElementById("cbom-input").value = JSON.stringify(sample, null, 2);
    }

    async function runCBOMAnalysis() {
      const raw = document.getElementById("cbom-input").value.trim();
      const profile = document.getElementById("cbom-profile").value;
      const container = document.getElementById("cbom-results");
      if (!raw) {
        container.innerHTML =
          '<div class="abstain-banner">' +
          "Paste a CBOM JSON or click Load Sample CycloneDX 1.6 CBOM." +
          "</div>";
        return;
      }
      let cbomObj;
      try {
        cbomObj = JSON.parse(raw);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Invalid JSON in CBOM input.</div>';
        setQubitMood("alert", "Invalid JSON in CBOM input.");
        return;
      }
      setQubitMood("curious", "Analyzing CycloneDX CBOM against PQC profile...");
      container.innerHTML = '<div class="subtitle">Analyzing CBOM...</div>';
      try {
        const res = await fetch("/api/cbom/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cbom: cbomObj, profile })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">CBOM analysis failed (HTTP ${res.status}).</div>`;
          setQubitMood("alert", "CBOM analysis failed.");
          return;
        }
        const report = await res.json();
        const score = Number(report.readiness_score || 0);
        const scoreClass = score >= 80 ? "ok" : (score >= 50 ? "warn" : "bad");
        const actions = report.recommended_actions || [];
        const actionsList = actions.map(a => `<li>${escapeHtml(a)}</li>`).join("");
        const actionsHtml = actions.length
          ? `<ul style="margin:0.5rem 0 1rem 1.25rem; font-size:0.85rem;">${actionsList}</ul>`
          : "";
        const rowsHtml = (report.findings || []).map(f => {
          const kbLinks = (f.kb_entry_ids || []).map(id => {
            const safeId = escapeHtml(id);
            return `<a href="#" onclick="openEntry('${safeId}'); return false;">${safeId}</a>`;
          }).join(", ") || "—";
          const compBadge = f.compliant
            ? '<span class="badge verified">compliant</span>'
            : '<span class="badge verdict-contradicted">non-compliant</span>';
          return `
            <tr>
              <td>${escapeHtml(f.asset_name)}</td>
              <td><strong>${escapeHtml(f.algorithm)}</strong></td>
              <td><span class="badge">${escapeHtml(f.quantum_risk)}</span></td>
              <td>${compBadge}</td>
              <td>${escapeHtml(f.deadline || "—")}</td>
              <td>${escapeHtml(f.migration_target)}</td>
              <td>${kbLinks}</td>
            </tr>
          `;
        }).join("");
        container.innerHTML = `
          <div class="health-bar" style="margin-bottom:0.75rem;">
            <span class="pill ${scoreClass}">Readiness Score: ${escapeHtml(score)}/100</span>
            <span class="pill">profile: ${escapeHtml(report.profile)}</span>
            <span class="pill">assets: ${escapeHtml(report.total_crypto_assets)}</span>
            <span class="pill ok">quantum-safe: ${escapeHtml(report.quantum_safe_count)}</span>
            <span class="pill bad">vulnerable: ${escapeHtml(report.vulnerable_count)}</span>
          </div>
          ${actionsHtml}
          <div style="overflow-x:auto;">
            <table>
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Algorithm</th>
                  <th>Quantum Risk</th>
                  <th>Status</th>
                  <th>Deadline</th>
                  <th>Migration Target</th>
                  <th>KB Entries</th>
                </tr>
              </thead>
              <tbody>
                ${rowsHtml || '<tr><td colspan="7">No cryptographic assets found.</td></tr>'}
              </tbody>
            </table>
          </div>
        `;
        setQubitMood(
          score >= 80 ? "verified" : "alert",
          `CBOM Readiness Score: ${score}/100 (${report.vulnerable_count} vulnerable).`
        );
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error analyzing CBOM.</div>';
        setQubitMood("alert", "Error analyzing CBOM.");
      }
    }

    async function runCBOMRoadmap() {
      const raw = document.getElementById("cbom-input").value.trim();
      const profile = document.getElementById("cbom-profile").value;
      const container = document.getElementById("cbom-roadmap-results");
      if (!raw) {
        container.innerHTML =
          '<div class="abstain-banner">' +
          "Paste a CBOM JSON or click Load Sample CycloneDX 1.6 CBOM." +
          "</div>";
        return;
      }
      let cbomObj;
      try {
        cbomObj = JSON.parse(raw);
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Invalid JSON in CBOM input.</div>';
        return;
      }
      setQubitMood("curious", "Generating 2026-2035 PQC migration roadmap...");
      container.innerHTML = '<div class="subtitle">Generating 2026-2035 roadmap...</div>';
      try {
        const res = await fetch("/api/roadmap", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cbom: cbomObj, profile })
        });
        if (!res.ok) {
          container.innerHTML =
            `<div class="abstain-banner">Roadmap generation failed (HTTP ${res.status}).</div>`;
          setQubitMood("alert", "Roadmap generation failed.");
          return;
        }
        const roadmap = await res.json();
        copyStore.roadmap = roadmap.markdown || "";
        const phases = roadmap.phases || [];
        const cardsHtml = phases.map(phase => {
          const assetsHtml = (phase.assets || []).map(a =>
            `<span class="badge">${escapeHtml(a)}</span>`
          ).join(" ") || '<span class="subtitle">No assets in this phase</span>';
          const actionsHtml = (phase.actions || []).map(act =>
            `<li>${escapeHtml(act)}</li>`
          ).join("");
          const kbHtml = (phase.kb_entry_ids || []).map(id => {
            const safeId = escapeHtml(id);
            return `<a href="#" onclick="openEntry('${safeId}'); return false;">${safeId}</a>`;
          }).join(", ");
          const phaseClass = phase.phase === "immediate_2026_2027"
            ? "bad"
            : (phase.phase === "compliant" ? "ok" : "warn");
          const phaseHeaderStyle =
            "display:flex; justify-content:space-between; " +
            "align-items:center; gap:0.5rem; flex-wrap:wrap;";
          const actionsListHtml = actionsHtml
            ? `<ul style="margin:0.5rem 0 0.25rem 1.25rem; font-size:0.85rem;">${actionsHtml}</ul>`
            : "";
          const kbLineHtml = kbHtml
            ? `<div class="subtitle" style="margin-top:0.35rem;">KB References: ${kbHtml}</div>`
            : "";
          return `
            <div class="card" style="margin-bottom:0.75rem;">
              <div style="${phaseHeaderStyle}">
                <strong>${escapeHtml(phase.title)}</strong>
                <span class="pill ${phaseClass}">${escapeHtml(phase.deadline)}</span>
              </div>
              <div style="margin-top:0.5rem;">${assetsHtml}</div>
              ${actionsListHtml}
              ${kbLineHtml}
            </div>
          `;
        }).join("");
        const emptyPhases = '<div class="subtitle">No roadmap phases generated.</div>';
        container.innerHTML = `
          <div class="health-bar" style="margin-bottom:0.75rem;">
            <span class="pill">as_of: ${escapeHtml(roadmap.as_of)}</span>
            <span class="pill">profile: ${escapeHtml(roadmap.profile)}</span>
            <span class="pill">readiness: ${escapeHtml(roadmap.readiness_score)}/100</span>
            <span class="pill">assets: ${escapeHtml(roadmap.total_assets)}</span>
          </div>
          <div class="card-grid">${cardsHtml || emptyPhases}</div>
        `;
        setQubitMood("celebrating", "2026-2035 Migration Roadmap generated!");
      } catch (err) {
        container.innerHTML = '<div class="abstain-banner">Error generating roadmap.</div>';
        setQubitMood("alert", "Error generating roadmap.");
      }
    }

    const TOUR_STEPS = [
      {
        tab: null,
        selector: "#health-bar",
        title: "Welcome & Live KB Manifest Integrity",
        body: "Qubit checks /api/health and /api/manifest on load so you always know the KB " +
          "validation status and SHA-256 manifest integrity."
      },
      {
        tab: "search",
        selector: "#search-form",
        title: "Grounded Search (RRF + T1-T4)",
        body: "Search across standards, algorithms, and advisories using Reciprocal Rank " +
          "Fusion and T1-T4 credibility tier weighting with fail-closed abstention."
      },
      {
        tab: "ask",
        selector: "#ask-form",
        title: "Grounded Q&A & Abstention",
        body: "Ask natural-language PQC questions via /api/ask. Answers are strictly " +
          "extractive with clickable claim citations, or abstain when evidence is thin."
      },
      {
        tab: "verify",
        selector: "#verify-form",
        title: "Claim Verifier & Policy Divergence",
        body: "Verify PQC claims against atomic provenance (/api/verify) and detect regional " +
          "policy divergences such as US NSA CNSA 2.0 vs EU BSI hybrid mandates."
      },
      {
        tab: "entries",
        selector: "#entries-list",
        title: "Entries & Verbatim Citations",
        body: "Browse curated KB entries (/api/entries) and inspect every atomic claim, " +
          "verbatim quote span, and T1-T4 verification badge."
      },
      {
        tab: "lineage",
        selector: "#lineage-form",
        title: "Lineage & Dependency Graph",
        body: "Trace standardizations, implementations, and supersessions across /api/lineage " +
          "and /api/graph."
      },
      {
        tab: "cbom",
        selector: "#tab-cbom .controls-inline",
        title: "CBOM Readiness & 2026-2035 Roadmap",
        body: "Analyze CycloneDX 1.6 CBOMs (/api/cbom/analyze) and generate a phased " +
          "2026-2035 PQC migration roadmap (/api/roadmap)."
      }
    ];

    function positionTourStep() {
      const step = TOUR_STEPS[tourIndex];
      if (!step) return;
      if (step.tab) switchTab(step.tab);
      const target = document.querySelector(step.selector);
      const spot = document.getElementById("tour-spotlight");
      const pop = document.getElementById("tour-popover");
      if (!target || !spot || !pop) return;
      const rect = target.getBoundingClientRect();
      const pad = 6;
      spot.style.top = `${Math.max(4, rect.top - pad)}px`;
      spot.style.left = `${Math.max(4, rect.left - pad)}px`;
      spot.style.width = `${Math.max(40, rect.width + pad * 2)}px`;
      spot.style.height = `${Math.max(32, rect.height + pad * 2)}px`;

      const popTop = rect.bottom + 14 + 210 < window.innerHeight
        ? rect.bottom + 14
        : Math.max(16, rect.top - 220);
      const popLeft = Math.min(Math.max(16, rect.left), window.innerWidth - 380);
      pop.style.top = `${popTop}px`;
      pop.style.left = `${Math.max(16, popLeft)}px`;

      document.getElementById("tour-title").textContent = step.title;
      document.getElementById("tour-body").textContent = step.body;
      document.getElementById("tour-counter").textContent =
        `${tourIndex + 1} / ${TOUR_STEPS.length}`;
      document.getElementById("tour-back-btn").disabled = tourIndex === 0;
      document.getElementById("tour-next-btn").textContent =
        tourIndex === TOUR_STEPS.length - 1 ? "Finish" : "Next";
      document.getElementById("tour-dots").innerHTML = TOUR_STEPS.map((_, idx) =>
        `<span class="tour-dot ${idx === tourIndex ? "active" : ""}"></span>`
      ).join("");
    }

    function startTour(idx) {
      tourIndex = Math.max(0, Math.min(idx || 0, TOUR_STEPS.length - 1));
      document.getElementById("tour-backdrop").classList.add("active");
      setQubitMood("curious", "Interactive tour active — follow the spotlight!");
      setTimeout(positionTourStep, 30);
    }

    function closeTour(skipped) {
      document.getElementById("tour-backdrop").classList.remove("active");
      safeStorageSet(TOUR_KEY, "1");
      if (skipped) {
        setQubitMood("curious", "Tour closed. Press ? anytime to replay.");
      } else {
        setQubitMood("celebrating", "Tour complete! Try an example from Qubit Guide.");
      }
    }

    function nextTourStep() {
      if (tourIndex >= TOUR_STEPS.length - 1) {
        closeTour(false);
        return;
      }
      tourIndex += 1;
      positionTourStep();
    }

    function prevTourStep() {
      if (tourIndex <= 0) return;
      tourIndex -= 1;
      positionTourStep();
    }

    function focusActiveInput() {
      const map = {
        search: "search-input",
        verify: "verify-input",
        entries: "entries-domain-filter",
        lineage: "lineage-entity-input",
        cbom: "cbom-input",
        ask: "ask-input"
      };
      const el = document.getElementById(map[activeTab]);
      if (el) el.focus();
    }

    document.addEventListener("keydown", e => {
      const tag = (e.target && e.target.tagName) || "";
      const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" ||
        (e.target && e.target.isContentEditable);
      if (e.key === "Escape") {
        const tour = document.getElementById("tour-backdrop");
        if (tour && tour.classList.contains("active")) {
          closeTour(true);
        } else {
          toggleDock(true);
        }
        return;
      }
      if (typing) return;
      if (e.key === "/") {
        e.preventDefault();
        focusActiveInput();
      } else if (e.key === "?") {
        e.preventDefault();
        startTour(0);
      }
    });

    window.addEventListener("resize", () => {
      const tour = document.getElementById("tour-backdrop");
      if (tour && tour.classList.contains("active")) positionTourStep();
    });

    applyTheme(safeStorageGet(THEME_KEY) || "dark");
    switchTab("search");
    loadHealth();
    loadEntries();
    loadLineage();
    if (!safeStorageGet(TOUR_KEY)) {
      startTour(0);
    }
  </script>
</body>
</html>
"""
