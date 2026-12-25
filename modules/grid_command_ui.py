"""Interactive 2D Catchment Grid, Street Routing, Playback & Virtual Tank Command Centre UI."""

import json
from typing import Dict, Any
import streamlit as st


def render_command_centre_html(sim_data: Dict[str, Any], height: int = 940) -> None:
    """Render the dark command-centre 10x10 grid + telemetry + playback HTML/JS simulation."""
    payload_json = json.dumps(sim_data)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  :root {{
    --bg: #050a14;
    --panel: #0b1324;
    --panel-2: #101b33;
    --border: #1e3254;
    --text: #e6f0ff;
    --muted: #8ea6cb;
    --cyan: #38bdf8;
    --green: #22c55e;
    --amber: #f59e0b;
    --orange: #f97316;
    --red: #ef4444;
    --blue: #2563eb;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: Inter, 'Segoe UI', system-ui, sans-serif; }}
  body {{ background: var(--bg); color: var(--text); overflow-x: hidden; }}

  /* Top Command Bar */
  .topbar {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    background: linear-gradient(90deg, #091224, #0f1d38, #091224);
    border: 1px solid var(--border); border-radius: 10px;
    padding: 8px 14px; margin-bottom: 8px; flex-wrap: wrap;
  }}
  .brand-wrap {{ display: flex; align-items: center; gap: 10px; }}
  .brand {{ font-weight: 800; font-size: 15px; letter-spacing: 0.4px; color: #f8fafc; }}
  .status-pill {{
    padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 700;
    border: 1px solid rgba(34,197,94,0.45); background: rgba(34,197,94,0.14); color: #4ade80;
  }}
  .status-pill.warn {{ border-color: rgba(245,158,11,0.5); background: rgba(245,158,11,0.15); color: #fbbf24; }}
  .status-pill.crit {{ border-color: rgba(239,68,68,0.55); background: rgba(239,68,68,0.18); color: #f87171; }}
  .top-stats {{ display: flex; align-items: center; gap: 14px; font-size: 12px; color: var(--muted); flex-wrap: wrap; }}
  .top-stats b {{ color: #f1f5f9; font-family: 'Consolas', monospace; }}
  .ok-tag {{ color: #4ade80; font-weight: 700; }}

  /* Secondary Toolbar */
  .toolbar {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
    padding: 6px 12px; margin-bottom: 8px; flex-wrap: wrap;
  }}
  .tb-group {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .tb-label {{ font-size: 10px; font-weight: 700; color: var(--muted); letter-spacing: 0.08em; margin-right: 4px; }}
  .tb-btn {{
    background: #12203b; color: #cbd5e1; border: 1px solid #263f6b; border-radius: 6px;
    padding: 4px 9px; font-size: 11px; font-weight: 600; cursor: pointer; transition: 0.15s;
  }}
  .tb-btn:hover {{ border-color: var(--cyan); color: #fff; }}
  .tb-btn.active {{ background: rgba(56,189,248,0.2); border-color: var(--cyan); color: #7dd3fc; }}
  .tb-btn.layer-on {{ background: rgba(37,99,235,0.25); border-color: #60a5fa; color: #e0f2fe; }}

  /* Main Split Workspace */
  .workspace {{ display: grid; grid-template-columns: 1.55fr 1fr; gap: 10px; align-items: start; }}
  @media (max-width: 780px) {{ .workspace {{ grid-template-columns: 1fr; }} }}

  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px;
  }}
  .card-title-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    margin-bottom: 8px; flex-wrap: wrap;
  }}
  .card-title {{ font-size: 12px; font-weight: 700; letter-spacing: 0.04em; color: #dbeafe; text-transform: uppercase; }}
  .legend {{ display: flex; align-items: center; gap: 9px; font-size: 10px; color: var(--muted); flex-wrap: wrap; }}
  .leg-item {{ display: flex; align-items: center; gap: 4px; }}
  .dot {{ width: 9px; height: 9px; border-radius: 2px; display: inline-block; }}

  /* Canvas Grid Wrapper */
  .canvas-wrap {{
    position: relative; width: 100%; background: #040811; border: 1px solid #172847;
    border-radius: 8px; overflow: hidden; display: flex; justify-content: center;
  }}
  canvas#gridCanvas {{ display: block; width: 100%; max-width: 650px; height: auto; cursor: crosshair; }}
  .tooltip {{
    position: absolute; pointer-events: none; display: none; z-index: 20;
    background: rgba(9, 17, 34, 0.95); border: 1px solid #38bdf8; border-radius: 8px;
    padding: 8px 10px; font-size: 11px; min-width: 175px; box-shadow: 0 8px 24px rgba(0,0,0,0.6);
  }}
  .tooltip h4 {{ font-size: 12px; color: #7dd3fc; margin-bottom: 5px; border-bottom: 1px solid #1e3254; padding-bottom: 3px; }}
  .tt-row {{ display: flex; justify-content: space-between; gap: 12px; margin: 2px 0; color: #cbd5e1; }}
  .tt-row b {{ color: #f8fafc; font-family: 'Consolas', monospace; }}

  /* Playback Scrubber */
  .playback-box {{
    margin-top: 8px; background: var(--panel-2); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px 10px;
  }}
  canvas#sparkCanvas {{ width: 100%; height: 42px; display: block; margin-bottom: 4px; }}
  .pb-controls {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-top: 6px; }}
  .pb-btns {{ display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }}
  .pb-btn {{
    background: #142442; color: #e2e8f0; border: 1px solid #284473; border-radius: 5px;
    padding: 4px 8px; font-size: 11px; font-weight: 600; cursor: pointer;
  }}
  .pb-btn.primary {{ background: #0284c7; border-color: #38bdf8; color: #fff; }}
  .pb-btn.active-spd {{ background: #1d4ed8; border-color: #60a5fa; color: #fff; }}
  input[type=range].scrubber {{ width: 100%; accent-color: #38bdf8; cursor: pointer; }}
  .time-readout {{ font-size: 11px; font-family: 'Consolas', monospace; color: #93c5fd; }}

  /* Right Column Modules */
  .right-col {{ display: flex; flex-direction: column; gap: 8px; max-height: 830px; overflow-y: auto; padding-right: 2px; }}
  .right-col::-webkit-scrollbar {{ width: 6px; }}
  .right-col::-webkit-scrollbar-thumb {{ background: #243b5e; border-radius: 4px; }}

  .sec-hdr {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
  .sec-title {{ font-size: 11px; font-weight: 800; letter-spacing: 0.06em; color: #93c5fd; text-transform: uppercase; }}
  .mini-badge {{ font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 999px; background: rgba(56,189,248,0.14); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.35); }}
  .mini-badge.green {{ background: rgba(34,197,94,0.14); color: #4ade80; border-color: rgba(34,197,94,0.35); }}
  .mini-badge.amber {{ background: rgba(245,158,11,0.15); color: #fbbf24; border-color: rgba(245,158,11,0.4); }}
  .mini-badge.red {{ background: rgba(239,68,68,0.15); color: #f87171; border-color: rgba(239,68,68,0.45); }}

  .kv-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; font-size: 11px; }}
  .kv-box {{ background: #0c162b; border: 1px solid #1b2f52; border-radius: 6px; padding: 6px 8px; }}
  .kv-lbl {{ font-size: 10px; color: var(--muted); }}
  .kv-val {{ font-size: 13px; font-weight: 700; font-family: 'Consolas', monospace; color: #f1f5f9; margin-top: 2px; }}

  .nav-controls {{ display: grid; grid-template-columns: 1fr 1fr 0.9fr; gap: 6px; margin-bottom: 6px; }}
  select.ctrl-sel {{
    background: #0c162b; color: #e2e8f0; border: 1px solid #263f6b; border-radius: 6px;
    padding: 4px 6px; font-size: 11px; width: 100%;
  }}
  .route-box {{
    background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.35);
    border-radius: 7px; padding: 7px 9px; font-size: 11px; margin-top: 4px;
  }}
  .route-box.blocked {{ background: rgba(239, 68, 68, 0.1); border-color: rgba(239, 68, 68, 0.45); }}
  .closed-box {{
    margin-top: 6px; background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.3);
    border-radius: 6px; padding: 6px 8px; font-size: 10.5px; color: #fecaca;
  }}

  /* Tank bars & full tank modal/panel */
  .tank-row {{ margin-bottom: 6px; font-size: 11px; }}
  .tank-top {{ display: flex; justify-content: space-between; margin-bottom: 2px; }}
  .bar-track {{ height: 7px; background: #091224; border: 1px solid #1d3254; border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: #38bdf8; transition: width 0.2s; }}

  .wb-row {{ display: flex; justify-content: space-between; font-size: 11px; padding: 3px 0; border-bottom: 1px dashed #1a2d4d; }}
  .wb-row:last-child {{ border-bottom: none; }}

  table.stn-tbl {{ width: 100%; border-collapse: collapse; font-size: 10.5px; }}
  table.stn-tbl th {{ text-align: left; color: var(--muted); padding: 4px 3px; border-bottom: 1px solid var(--border); }}
  table.stn-tbl td {{ padding: 4px 3px; border-bottom: 1px solid #13223d; font-family: 'Consolas', monospace; }}

  /* Full Underground Tank Section */
  .tanks-panel {{ margin-top: 10px; }}
  .tank-cards-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
  @media (max-width: 900px) {{ .tank-cards-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  .tank-card {{
    background: #0c1528; border: 1px solid #1e355a; border-radius: 8px; padding: 8px 10px;
    display: flex; gap: 10px; align-items: center;
  }}
  .tank-gauge-col {{
    width: 22px; height: 82px; background: #060d1a; border: 1px solid #2b4775; border-radius: 5px;
    position: relative; overflow: hidden; flex-shrink: 0;
  }}
  .tank-gauge-water {{
    position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(180deg, #38bdf8, #0284c7);
    transition: height 0.25s;
  }}
  .tank-meta {{ flex: 1; font-size: 10.5px; }}
  .tank-meta h5 {{ font-size: 11.5px; color: #e2e8f0; margin-bottom: 3px; display: flex; justify-content: space-between; }}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand-wrap">
    <span class="brand">🌧️ DRAIN OUT • Velachery Digital Twin</span>
    <span id="topStatusPill" class="status-pill">● Normal Operations</span>
  </div>
  <div class="top-stats">
    <span>SIM RAIN: <b id="topRain">0.0 mm/h</b></span>
    <span>PEAK DEPTH: <b id="topPeak">0.0 cm</b></span>
    <span>MASS BALANCE: <b id="topBalance" class="ok-tag">0.00 m³ (OK)</b></span>
    <span>SCENARIO: <b id="topScenario">-</b></span>
  </div>
</div>

<div class="toolbar">
  <div class="tb-group">
    <span class="tb-label">SIMULATE:</span>
    <button class="tb-btn" data-mode="surge" onclick="setMode('surge')">💧 Water Surge</button>
    <button class="tb-btn" data-mode="block" onclick="setMode('block')">🚧 Blockages</button>
    <button class="tb-btn" data-mode="desilt" onclick="setMode('desilt')">🧹 Dep/Silt</button>
    <button class="tb-btn active" data-mode="manual" onclick="setMode('manual')">👆 Manual</button>
    <button class="tb-btn" onclick="clearEdits()" title="Reset interactive cell clicks">↺ Clear Edits</button>
  </div>
  <div class="tb-group">
    <span class="tb-label">LAYERS:</span>
    <button class="tb-btn" data-layer="elevation" onclick="toggleLayer('elevation')">Elevation</button>
    <button class="tb-btn layer-on" data-layer="vectors" onclick="toggleLayer('vectors')">Vectors</button>
    <button class="tb-btn layer-on" data-layer="roads" onclick="toggleLayer('roads')">Roads</button>
    <button class="tb-btn layer-on" data-layer="stations" onclick="toggleLayer('stations')">Stations</button>
    <button class="tb-btn layer-on" data-layer="radar" onclick="toggleLayer('radar')">Radar</button>
    <button class="tb-btn layer-on" data-layer="risk" onclick="toggleLayer('risk')">Risk</button>
  </div>
</div>

<div class="workspace">
  <!-- LEFT: 10x10 Catchment Grid & Playback -->
  <div>
    <div class="card">
      <div class="card-title-row">
        <div class="card-title">Velachery Inundation &amp; Street Network (10×10 IDW from 30-Node DAG)</div>
        <div class="legend">
          <span class="leg-item"><i class="dot" style="background:#0f2744"></i>Safe (&lt;5cm)</span>
          <span class="leg-item"><i class="dot" style="background:#0284c7"></i>Low (5-15)</span>
          <span class="leg-item"><i class="dot" style="background:#d97706"></i>Med (15-30)</span>
          <span class="leg-item"><i class="dot" style="background:#ea580c"></i>High (30-50)</span>
          <span class="leg-item"><i class="dot" style="background:#dc2626"></i>Crit (&gt;50)</span>
          <span class="leg-item"><i class="dot" style="background:#22c55e"></i>Safe Route</span>
        </div>
      </div>

      <div class="canvas-wrap">
        <canvas id="gridCanvas" width="640" height="640"></canvas>
        <div id="cellTooltip" class="tooltip"></div>
      </div>

      <div class="playback-box">
        <canvas id="sparkCanvas" width="620" height="42"></canvas>
        <input id="timeScrubber" class="scrubber" type="range" min="0" max="72" value="0" oninput="seekFrame(this.value)" />
        <div class="pb-controls">
          <div class="pb-btns">
            <button id="playBtn" class="pb-btn primary" onclick="togglePlay()">▶ Play</button>
            <button class="pb-btn" onclick="stepFrame(-1)">⏮ -5m</button>
            <button class="pb-btn" onclick="stepFrame(1)">⏭ +5m</button>
            <button class="pb-btn active-spd" data-spd="1" onclick="setSpeed(1)">1x</button>
            <button class="pb-btn" data-spd="2" onclick="setSpeed(2)">2x</button>
            <button class="pb-btn" data-spd="5" onclick="setSpeed(5)">5x</button>
            <button class="pb-btn" onclick="resetPlayback()">↺ Reset</button>
          </div>
          <div class="time-readout" id="timeReadout">Forecast Time: +0 min (t=0s)</div>
        </div>
      </div>
    </div>
  </div>

  <!-- RIGHT: Telemetry, Radar, Navigation, Tanks, Water Balance, Stations -->
  <div class="right-col">
    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Flood Forecast &amp; Water Level Summary</span>
        <span id="forecastBadge" class="mini-badge green">LIVE SIM</span>
      </div>
      <div class="kv-grid">
        <div class="kv-box">
          <div class="kv-lbl">Grid Depth Range</div>
          <div class="kv-val" id="fcRange">0.0 - 0.0 cm</div>
        </div>
        <div class="kv-box">
          <div class="kv-lbl">XGB vs Physics Agree</div>
          <div class="kv-val" id="fcMlConf">98.0% conf</div>
        </div>30-node Velachery Rational/Manning physics + batched XGBoost surrogate active.
      </div>
      <div id="fcNarrative" style="font-size:11px;color:#9fb3d1;margin-top:6px;">
        
      </div>
    </div>

    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Radar Rainfall Nowcasting</span>
        <span class="mini-badge">CELL ACTIVE</span>
      </div>
      <div class="kv-grid">
        <div class="kv-box"><div class="kv-lbl">Storm Speed &amp; Bearing</div><div class="kv-val" id="radSpeed">-</div></div>
        <div class="kv-box"><div class="kv-lbl">Peak Rain Rate</div><div class="kv-val" id="radPeak">0.0 mm/h</div></div>
        <div class="kv-box"><div class="kv-lbl">Convective Growth</div><div class="kv-val" id="radGrowth">+0.0 mm/h²</div></div>
        <div class="kv-box"><div class="kv-lbl">2-Hr Rain Confidence</div><div class="kv-val" id="radConf">96.0%</div></div>
      </div>
    </div>

    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Emergency Safe Navigation (Dijkstra Shortest-Path)</span>
        <button class="tb-btn" onclick="recomputeRoute()">↻ Recalculate</button>
      </div>
      <div class="nav-controls">
        <select id="origSel" class="ctrl-sel" onchange="recomputeRoute()"></select>
        <select id="destSel" class="ctrl-sel" onchange="recomputeRoute()"></select>
        <select id="vehSel" class="ctrl-sel" onchange="recomputeRoute()">
          <option value="Car">Car (≤25cm)</option>
          <option value="Ambulance">Ambulance (≤30cm)</option>
          <option value="Rescue Truck">Truck (≤45cm)</option>
        </select>
      </div>
      <div id="routeBox" class="route-box">
        <div style="font-weight:700;color:#6ee7b7;" id="routePath">-</div>
        <div style="color:#cbd5e1;margin-top:2px;" id="routeMeta">-</div>
      </div>
      <div id="closedBox" class="closed-box">All primary roads open and passable.</div>
    </div>

    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Velachery Trunk Conduits (6 Pipes)</span>
        <button class="tb-btn" onclick="toggleTankPanel()">Inspect Pipe Gauges ▾</button>
      </div>
      <div id="compactTanks"></div>
    </div>

    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Water Balance Tracker</span>
        <span id="wbBadge" class="mini-badge green">Balanced (0.00 m³)</span>
      </div>
      <div class="wb-row"><span>Rainwater Inflow</span><b id="wbRain">0.00 m³</b></div>
      <div class="wb-row"><span>Surface Water Storage</span><b id="wbSurf">0.00 m³</b></div>
      <div class="wb-row"><span>Subsurface Retention (N/A)</span><b id="wbDrain">0.00 m³</b></div>
      <div class="wb-row"><span>Conduit Outflow</span><b id="wbOut">0.00 m³</b></div>
      <div class="wb-row"><span>Mass Balance Residual</span><b id="wbRes" class="ok-tag">0.00 m³</b></div>
    </div>

    <div class="card">
      <div class="sec-hdr">
        <span class="sec-title">Field Sensor Stations (Simulated)</span>
        <span class="mini-badge green">6 NODES</span>
      </div>
      <table class="stn-tbl">
        <thead><tr><th>ID</th><th>Location</th><th>Level</th><th>Source</th><th>XGB−Phys</th></tr></thead>
        <tbody id="stationsBody"></tbody>
      </table>
    </div>
  </div>
</div>

<!-- BOTTOM: Underground Storm Drainage Virtual Storage Tanks -->
<div id="fullTanksPanel" class="card tanks-panel">
  <div class="card-title-row">
    <div class="card-title">Velachery Trunk Conduits — Live 5-Min Flow &amp; Utilization</div>
    <span id="networkTankBadge" class="mini-badge green">NETWORK: CONDUIT CLEAR</span>
  </div>
  <div id="tankCardsGrid" class="tank-cards-grid"></div>
</div>

<script>
const SIM = {payload_json};
let frameIdx = 0;
let playing = false;
let speed = 1;
let playTimer = null;
let mode = "manual";
let showFullTanks = true;
const layers = {{ elevation: false, vectors: true, roads: true, stations: true, radar: true, risk: true }};

// User interactive grid modifiers: cellOverrides[r][c] = {{ depthDelta: 0, blocked: false, desilted: false }}
const cellOverrides = Array.from({{ length: 10 }}, () =>
  Array.from({{ length: 10 }}, () => ({{ depthDelta: 0, blocked: false, desilted: false }}))
);

const canvas = document.getElementById("gridCanvas");
const ctx = canvas.getContext("2d");
const sparkCanvas = document.getElementById("sparkCanvas");
const sctx = sparkCanvas.getContext("2d");
const tooltip = document.getElementById("cellTooltip");

let currentRoute = null;

function initSelectors() {{
  const nodeNames = Object.keys(SIM.street_nodes);
  const oSel = document.getElementById("origSel");
  const dSel = document.getElementById("destSel");
  nodeNames.forEach(n => {{
    oSel.add(new Option(n, n));
    dSel.add(new Option(n, n));
  }});
  oSel.value = SIM.default_origin || nodeNames[0];
  dSel.value = SIM.default_destination || nodeNames[1];
  document.getElementById("topScenario").textContent = SIM.scenario;
  document.getElementById("timeScrubber").max = SIM.frames.length - 1;
}}

function getEffectiveDepth(r, c, frame) {{
  const base = frame.depth_grid[r][c];
  const ov = cellOverrides[r][c];
  let adj = base + ov.depthDelta + (ov.blocked ? 12.0 : 0.0) - (ov.desilted ? 7.0 : 0.0);
  return Math.max(0.0, Math.round(adj * 10) / 10);
}}

function riskMeta(depth) {{
  if (depth < 5) return {{ state: "SAFE", color: "#0b223f", text: "#7dd3fc" }};
  if (depth < 15) return {{ state: "LOW", color: "#0369a1", text: "#e0f2fe" }};
  if (depth < 30) return {{ state: "MED", color: "#b45309", text: "#fef3c7" }};
  if (depth < 50) return {{ state: "HIGH", color: "#c2410c", text: "#ffedd5" }};
  return {{ state: "CRITICAL", color: "#b91c1c", text: "#fee2e2" }};
}}

function computeClientRoute(frame) {{
  const origin = document.getElementById("origSel").value;
  const dest = document.getElementById("destSel").value;
  const veh = document.getElementById("vehSel").value;
  const limits = {{ "Car": 25.0, "Ambulance": 30.0, "Rescue Truck": 45.0 }};
  const limit = limits[veh] || 25.0;

  const adj = {{}};
  Object.keys(SIM.street_nodes).forEach(k => adj[k] = []);
  const closed = [];

  SIM.street_edges.forEach(e => {{
    const n0 = SIM.street_nodes[e.u], n1 = SIM.street_nodes[e.v];
    let maxD = 0;
    for (let i = 0; i <= 6; i++) {{
      const a = i / 6;
      const rr = Math.min(9, Math.max(0, Math.round(n0.row + a * (n1.row - n0.row))));
      const cc = Math.min(9, Math.max(0, Math.round(n0.col + a * (n1.col - n0.col))));
      const d = getEffectiveDepth(rr, cc, frame);
      if (d > maxD) maxD = d;
    }}
    if (maxD > limit) {{
      closed.push({{ road: e.name, depth: maxD }});
    }} else {{
      const w = e.base_time * (1 + (maxD / limit) * 0.65);
      adj[e.u].push({{ to: e.v, w, road: e.name, depth: maxD }});
      adj[e.v].push({{ to: e.u, w, road: e.name, depth: maxD }});
    }}
  }});

  if (origin === dest) {{
    return {{ found: true, nodes: [origin], edges: [], text: origin, roads: "At destination", eta: 0, exp: 0, closed, limit }};
  }}

  // Dijkstra
  const dist = {{}}, prev = {{}}, prevEdge = {{}}, vis = new Set();
  Object.keys(SIM.street_nodes).forEach(k => dist[k] = Infinity);
  dist[origin] = 0;

  while (true) {{
    let u = null, best = Infinity;
    for (const k of Object.keys(dist)) {{
      if (!vis.has(k) && dist[k] < best) {{ best = dist[k]; u = k; }}
    }}
    if (u === null || u === dest) break;
    vis.add(u);
    for (const edge of adj[u]) {{
      const alt = dist[u] + edge.w;
      if (alt < dist[edge.to]) {{
        dist[edge.to] = alt;
        prev[edge.to] = u;
        prevEdge[edge.to] = edge;
      }}
    }}
  }}

  if (dist[dest] === Infinity) {{
    return {{ found: false, nodes: [], edges: [], text: "No passable route for " + veh, roads: "Corridors exceed " + limit + " cm", eta: null, exp: null, closed, limit }};
  }}

  const nodes = [], edges = [], roadNames = [];
  let maxExp = 0, cur = dest;
  while (cur) {{
    nodes.unshift(cur);
    if (prevEdge[cur]) {{
      edges.unshift([prev[cur], cur]);
      roadNames.unshift(prevEdge[cur].road);
      if (prevEdge[cur].depth > maxExp) maxExp = prevEdge[cur].depth;
    }}
    cur = prev[cur];
  }}
  return {{
    found: true, nodes, edges,
    text: nodes.join(" → "),
    roads: roadNames.join(" → "),
    eta: Math.round(dist[dest] * 10) / 10,
    exp: Math.round(maxExp * 10) / 10,
    closed, limit
  }};
}}

function drawGrid() {{
  const frame = SIM.frames[frameIdx];
  const W = canvas.width, H = canvas.height;
  const pad = 22;
  const cellW = (W - 2 * pad) / 10;
  const cellH = (H - 2 * pad) / 10;

  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = "#040811";
  ctx.fillRect(0, 0, W, H);

  // Draw 10x10 cells
  for (let r = 0; r < 10; r++) {{
    for (let c = 0; c < 10; c++) {{
      const x = pad + c * cellW;
      const y = pad + r * cellH;
      const depth = getEffectiveDepth(r, c, frame);
      const rm = riskMeta(depth);
      const ov = cellOverrides[r][c];

      ctx.fillStyle = layers.risk ? rm.color : "#0b172c";
      ctx.fillRect(x + 1, y + 1, cellW - 2, cellH - 2);

      ctx.strokeStyle = ov.blocked ? "#ef4444" : (ov.desilted ? "#22c55e" : "#1c3358");
      ctx.lineWidth = (ov.blocked || ov.desilted) ? 2 : 1;
      ctx.strokeRect(x + 1, y + 1, cellW - 2, cellH - 2);

      const cellId = "C" + String(r * 10 + c).padStart(3, "0");
      ctx.fillStyle = "rgba(226, 232, 240, 0.72)";
      ctx.font = "9px Consolas, monospace";
      ctx.fillText(cellId, x + 4, y + 12);

      if (layers.elevation) {{
        ctx.fillStyle = "#93c5fd";
        ctx.font = "bold 10px Consolas, monospace";
        ctx.fillText(SIM.dem[r][c].toFixed(1) + "m", x + 5, y + cellH - 8);
      }} else {{
        ctx.fillStyle = rm.text;
        ctx.font = "bold 10px Consolas, monospace";
        ctx.fillText(depth.toFixed(1) + "cm", x + 5, y + cellH - 8);
      }}

      if (ov.blocked) {{
        ctx.fillStyle = "#fca5a5";
        ctx.font = "bold 9px sans-serif";
        ctx.fillText("BLK", x + cellW - 22, y + 12);
      }}

      // Drainage steepest-descent vector arrow
      if (layers.vectors) {{
        let bestR = r, bestC = c, bestE = SIM.dem[r][c];
        [[-1,0],[1,0],[0,-1],[0,1]].forEach(([dr, dc]) => {{
          const nr = r + dr, nc = c + dc;
          if (nr >= 0 && nr < 10 && nc >= 0 && nc < 10 && SIM.dem[nr][nc] < bestE) {{
            bestE = SIM.dem[nr][nc]; bestR = nr; bestC = nc;
          }}
        }});
        if (bestR !== r || bestC !== c) {{
          const cx = x + cellW * 0.5, cy = y + cellH * 0.5;
          const dx = (bestC - c) * 10, dy = (bestR - r) * 10;
          ctx.strokeStyle = "rgba(125, 211, 252, 0.45)";
          ctx.lineWidth = 1.3;
          ctx.beginPath();
          ctx.moveTo(cx - dx * 0.3, cy - dy * 0.3);
          ctx.lineTo(cx + dx * 0.6, cy + dy * 0.6);
          ctx.stroke();
        }}
      }}
    }}
  }}

  // Radar storm core & direction overlay
  if (layers.radar) {{
    const prog = frame.t_min / 360.0;
    const scx = pad + (1.5 + 7.0 * prog + 0.5) * cellW;
    const scy = pad + (2.0 + 6.0 * prog + 0.5) * cellH;
    const grad = ctx.createRadialGradient(scx, scy, 12, scx, scy, 175);
    grad.addColorStop(0, "rgba(56, 189, 248, 0.25)");
    grad.addColorStop(1, "rgba(56, 189, 248, 0.0)");
    ctx.fillStyle = grad;
    ctx.beginPath(); ctx.arc(scx, scy, 175, 0, Math.PI * 2); ctx.fill();

    // Storm banner pill top-left inside grid
    ctx.fillStyle = "rgba(7, 15, 30, 0.88)";
    ctx.fillRect(pad + 6, pad + 6, 265, 22);
    ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 1;
    ctx.strokeRect(pad + 6, pad + 6, 265, 22);
    ctx.fillStyle = "#7dd3fc"; ctx.font = "bold 10px Consolas, monospace";
    const sc = SIM.config;
    ctx.fillText(`STORM DIRECTION: ${{sc.storm_dir_deg}}° (${{sc.storm_dir_label}}) • ${{sc.storm_speed_kmh.toFixed(1)}} km/h`, pad + 14, pad + 20);
  }}

  // Street Network + Emergency Safe Route
  currentRoute = computeClientRoute(frame);
  if (layers.roads) {{
    const activeSet = new Set((currentRoute.edges || []).map(p => p[0] + "|" + p[1]));
    const closedNames = new Set((currentRoute.closed || []).map(c => c.road));

    SIM.street_edges.forEach(e => {{
      const n0 = SIM.street_nodes[e.u], n1 = SIM.street_nodes[e.v];
      const x0 = pad + (n0.col + 0.5) * cellW, y0 = pad + (n0.row + 0.5) * cellH;
      const x1 = pad + (n1.col + 0.5) * cellW, y1 = pad + (n1.row + 0.5) * cellH;
      const isRoute = activeSet.has(e.u + "|" + e.v) || activeSet.has(e.v + "|" + e.u);
      const isClosed = closedNames.has(e.name);

      ctx.save();
      ctx.beginPath();
      ctx.moveTo(x0, y0); ctx.lineTo(x1, y1);
      if (isRoute) {{
        ctx.strokeStyle = "#22c55e"; ctx.lineWidth = 4.5;
      }} else if (isClosed) {{
        ctx.strokeStyle = "#ef4444"; ctx.lineWidth = 2.5; ctx.setLineDash([5, 4]);
      }} else {{
        ctx.strokeStyle = "rgba(148, 163, 184, 0.55)"; ctx.lineWidth = 2.2;
      }}
      ctx.stroke();
      ctx.restore();

      // Road label
      ctx.fillStyle = isRoute ? "#86efac" : (isClosed ? "#fca5a5" : "#cbd5e1");
      ctx.font = "9px sans-serif";
      ctx.fillText(e.name.split(" ")[0], (x0 + x1) / 2 - 22, (y0 + y1) / 2 - 4);
    }});

    Object.entries(SIM.street_nodes).forEach(([name, nd]) => {{
      const x = pad + (nd.col + 0.5) * cellW, y = pad + (nd.row + 0.5) * cellH;
      const onRoute = currentRoute.nodes.includes(name);
      ctx.fillStyle = onRoute ? "#22c55e" : "#1e3a5f";
      ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#f8fafc"; ctx.lineWidth = 1.2; ctx.stroke();
    }});
  }}

  // Field Monitoring Stations
  if (layers.stations) {{
    frame.stations.forEach(s => {{
      const x = pad + (s.col + 0.5) * cellW, y = pad + (s.row + 0.5) * cellH;
      ctx.fillStyle = "#f59e0b";
      ctx.beginPath(); ctx.arc(x, y, 10, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#070e1b"; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = "#070e1b"; ctx.font = "bold 10px sans-serif";
      ctx.fillText(s.pin, x - 3.5, y + 3.5);
    }});
  }}
}}

function drawSparkline() {{
  const W = sparkCanvas.width, H = sparkCanvas.height;
  sctx.clearRect(0, 0, W, H);
  const frames = SIM.frames;
  const maxD = Math.max(10, ...frames.map(f => f.max_depth_cm));

  // Depth line
  sctx.strokeStyle = "#f97316"; sctx.lineWidth = 2;
  sctx.beginPath();
  frames.forEach((f, idx) => {{
    const x = (idx / (frames.length - 1)) * (W - 10) + 5;
    const y = H - 6 - (f.max_depth_cm / maxD) * (H - 12);
    if (idx === 0) sctx.moveTo(x, y); else sctx.lineTo(x, y);
  }});
  sctx.stroke();

  // Playhead
  const px = (frameIdx / (frames.length - 1)) * (W - 10) + 5;
  sctx.strokeStyle = "#38bdf8"; sctx.lineWidth = 2;
  sctx.beginPath(); sctx.moveTo(px, 2); sctx.lineTo(px, H - 2); sctx.stroke();
}}

function updatePanels() {{
  const frame = SIM.frames[frameIdx];
  document.getElementById("timeScrubber").value = frameIdx;
  document.getElementById("timeReadout").textContent = `Forecast Time: +${{frame.t_min}} min (t=${{frame.t_min * 60}}s)`;

  // Top bar
  document.getElementById("topRain").textContent = frame.mean_rain_mm_hr.toFixed(1) + " mm/h";
  document.getElementById("topPeak").textContent = frame.max_depth_cm.toFixed(1) + " cm";
  const wb = frame.water_balance;
  document.getElementById("topBalance").textContent = `${{wb.residual_m3.toFixed(2)}} m³ (OK)`;

  const pill = document.getElementById("topStatusPill");
  pill.textContent = "● " + frame.op_status;
  pill.className = "status-pill " + (frame.op_status.includes("Critical") ? "crit" : (frame.op_status.includes("Advisory") ? "warn" : ""));

  // Forecast & Radar
  document.getElementById("fcRange").textContent = frame.depth_range_str;
  document.getElementById("fcMlConf").textContent = frame.ml_confidence_pct.toFixed(1) + "% agree";
  document.getElementById("radSpeed").textContent = `${{SIM.config.storm_speed_kmh}} km/h (${{SIM.config.storm_dir_label}})`;
  document.getElementById("radPeak").textContent = frame.peak_rain_mm_hr.toFixed(1) + " mm/h";
  document.getElementById("radGrowth").textContent = `${{frame.convective_growth_mm_h2 >= 0 ? "+" : ""}}${{frame.convective_growth_mm_h2.toFixed(1)}} mm/h²`;
  document.getElementById("radConf").textContent = frame.rain_confidence_pct.toFixed(1) + "%";

  // Safe Route UI
  const rBox = document.getElementById("routeBox");
  const rPath = document.getElementById("routePath");
  const rMeta = document.getElementById("routeMeta");
  const cBox = document.getElementById("closedBox");
  if (currentRoute.found) {{
    rBox.className = "route-box";
    rPath.style.color = "#6ee7b7";
    rPath.textContent = "Safe Corridor: " + currentRoute.text;
    rMeta.textContent = `Via: ${{currentRoute.roads}} • ETA: ${{currentRoute.eta}} min • Max Exposure: ${{currentRoute.exp}} cm`;
  }} else {{
    rBox.className = "route-box blocked";
    rPath.style.color = "#fca5a5";
    rPath.textContent = currentRoute.text;
    rMeta.textContent = currentRoute.roads;
  }}

  if (currentRoute.closed.length > 0) {{
    cBox.style.display = "block";
    cBox.style.background = "rgba(239,68,68,0.08)";
    cBox.style.borderColor = "rgba(239,68,68,0.3)";
    cBox.style.color = "#fecaca";
    cBox.textContent = `CLOSED ROADS (>${{currentRoute.limit}} cm): ` +
    currentRoute.closed.map(c => `${{c.road}} (${{c.depth}} cm)`).join(", ");
  }} else {{
    cBox.style.display = "block";
    cBox.style.background = "rgba(34,197,94,0.08)";
    cBox.style.borderColor = "rgba(34,197,94,0.3)";
    cBox.style.color = "#bbf7d0";
    cBox.textContent = `All primary roads open (threshold ≤ ${{currentRoute.limit}} cm).`;
  }}

  // Compact & Full Tanks
  const cTanks = document.getElementById("compactTanks");
  const fTanks = document.getElementById("tankCardsGrid");
  cTanks.innerHTML = "";
  fTanks.innerHTML = "";
  let anySurcharge = false;

  frame.tanks.forEach(t => {{
    if (t.status === "SURCHARGING") anySurcharge = true;
    const barCol = t.status === "SURCHARGING" ? "#ef4444" : (t.status === "NEAR_CAPACITY" ? "#f59e0b" : "#38bdf8");
    const badgeCls = t.status === "SURCHARGING" ? "red" : (t.status === "NEAR_CAPACITY" ? "amber" : "green");

    cTanks.innerHTML += `
      <div class="tank-row">
        <div class="tank-top"><span><b>${{t.id}}</b> ${{t.name}}</span><span>${{t.utilization_pct}}% • ${{t.status}}</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${{Math.min(100, t.utilization_pct)}}%;background:${{barCol}}"></div></div>
      </div>`;

    fTanks.innerHTML += `
      <div class="tank-card">
        <div class="tank-gauge-col"><div class="tank-gauge-water" style="height:${{Math.min(100, t.utilization_pct)}}%;background:${{barCol}}"></div></div>
        <div class="tank-meta">
          <h5><span>${{t.id}} • ${{t.name}}</span><span class="mini-badge ${{badgeCls}}">${{t.status}}</span></h5>
          <div>5-Min Vol: <b>${{t.vol_m3}} / ${{t.capacity_m3}} m³ (${{t.utilization_pct}}%)</b></div>
          <div>Inflow: <b>${{t.inflow_ls}} L/s</b> • Outflow: <b>${{t.outflow_ls}} L/s</b></div>
          <div>Spill: <b>${{t.spill_ls}} L/s</b> • Node Depth: <b>${{t.stage_cm}} cm</b></div>
        </div>
      </div>`;
  }});

  const netBadge = document.getElementById("networkTankBadge");
  netBadge.textContent = anySurcharge ? "NETWORK: SURCHARGING" : "NETWORK: CONDUIT CLEAR";
  netBadge.className = "mini-badge " + (anySurcharge ? "red" : "green");

  // Water balance
  document.getElementById("wbRain").textContent = wb.rain_inflow_m3.toFixed(2) + " m³";
  document.getElementById("wbSurf").textContent = wb.surface_change_m3.toFixed(2) + " m³";
  document.getElementById("wbDrain").textContent = wb.drain_storage_m3.toFixed(2) + " m³";
  document.getElementById("wbOut").textContent = wb.conduit_outflow_m3.toFixed(2) + " m³";
  document.getElementById("wbRes").textContent = wb.residual_m3.toFixed(2) + " m³";

  // Stations table
  const sBody = document.getElementById("stationsBody");
  sBody.innerHTML = frame.stations.map(s => {{
    const lvl = getEffectiveDepth(s.row, s.col, frame);
    const hCol = s.health === "FALLBACK" ? "#fbbf24" : "#4ade80";
    return `<tr><td>${{s.id}}</td><td>${{s.name}}</td><td>${{lvl.toFixed(1)}} cm</td><td style="color:${{hCol}}">${{s.health}}</td><td>${{s.drift_cm >= 0 ? "+" : ""}}${{s.drift_cm}} cm</td></tr>`;
  }}).join("");
}}

function renderAll() {{
  drawGrid();
  drawSparkline();
  updatePanels();
}}

function setMode(m) {{
  mode = m;
  document.querySelectorAll(".tb-btn[data-mode]").forEach(b => b.classList.toggle("active", b.dataset.mode === m));
}}

function toggleLayer(l) {{
  layers[l] = !layers[l];
  document.querySelectorAll(`.tb-btn[data-layer="${{l}}"]`).forEach(b => b.classList.toggle("layer-on", layers[l]));
  renderAll();
}}

function clearEdits() {{
  for (let r = 0; r < 10; r++) for (let c = 0; c < 10; c++) cellOverrides[r][c] = {{ depthDelta: 0, blocked: false, desilted: false }};
  renderAll();
}}

function toggleTankPanel() {{
  showFullTanks = !showFullTanks;
  document.getElementById("fullTanksPanel").style.display = showFullTanks ? "block" : "none";
}}

function recomputeRoute() {{ renderAll(); }}
function seekFrame(idx) {{ frameIdx = parseInt(idx, 10) || 0; renderAll(); }}
function stepFrame(delta) {{
  frameIdx = Math.max(0, Math.min(SIM.frames.length - 1, frameIdx + delta));
  renderAll();
}}
function setSpeed(s) {{
  speed = s;
  document.querySelectorAll(".pb-btn[data-spd]").forEach(b => b.classList.toggle("active-spd", parseInt(b.dataset.spd, 10) === s));
  if (playing) {{ stopLoop(); startLoop(); }}
}}
function startLoop() {{
  playTimer = setInterval(() => {{
    if (frameIdx >= SIM.frames.length - 1) {{ togglePlay(); return; }}
    frameIdx += 1;
    renderAll();
  }}, Math.max(80, 420 / speed));
}}
function stopLoop() {{ if (playTimer) {{ clearInterval(playTimer); playTimer = null; }} }}
function togglePlay() {{
  playing = !playing;
  const btn = document.getElementById("playBtn");
  btn.textContent = playing ? "⏸ Pause" : "▶ Play";
  if (playing) startLoop(); else stopLoop();
}}
function resetPlayback() {{
  if (playing) togglePlay();
  frameIdx = 0;
  renderAll();
}}

// Canvas hover tooltip & click interaction
canvas.addEventListener("mousemove", (ev) => {{
  const rect = canvas.getBoundingClientRect();
  const scaleX = canvas.width / rect.width;
  const scaleY = canvas.height / rect.height;
  const cx = (ev.clientX - rect.left) * scaleX;
  const cy = (ev.clientY - rect.top) * scaleY;
  const pad = 22, cellW = (canvas.width - 2 * pad) / 10;
  const c = Math.floor((cx - pad) / cellW);
  const r = Math.floor((cy - pad) / cellW);

  if (r < 0 || r >= 10 || c < 0 || c >= 10) {{ tooltip.style.display = "none"; return; }}
  const frame = SIM.frames[frameIdx];
  const depth = getEffectiveDepth(r, c, frame);
  const modelD = frame.model_depth_grid[r][c];
  const corr = frame.corr_grid[r][c];
  const rm = riskMeta(depth);
  const cellId = "C" + String(r * 10 + c).padStart(3, "0");

  tooltip.innerHTML = `
    <h4>Grid ${{cellId}} (R${{r}}, C${{c}})</h4>
    <div class="tt-row"><span>Elevation:</span><b>${{SIM.dem[r][c].toFixed(1)}} m</b></div>
    <div class="tt-row"><span>Water Depth:</span><b>${{depth.toFixed(1)}} cm</b></div>
    <div class="tt-row"><span>XGBoost Depth:</span><b>${{modelD.toFixed(1)}} cm</b></div>
    <div class="tt-row"><span>XGB − Physics:</span><b>${{corr >= 0 ? "+" : ""}}${{corr.toFixed(2)}} cm</b></div>
    <div class="tt-row"><span>Risk State:</span><b style="color:${{rm.text}}">${{rm.state}}</b></div>
    <div class="tt-row"><span>XGB Agreement:</span><b>${{frame.ml_confidence_pct.toFixed(0)}}%</b></div>
  `;
  tooltip.style.display = "block";
  tooltip.style.left = Math.min(rect.width - 190, Math.max(8, ev.clientX - rect.left + 12)) + "px";
  tooltip.style.top = Math.min(rect.height - 140, Math.max(8, ev.clientY - rect.top + 12)) + "px";
}});

canvas.addEventListener("mouseleave", () => {{ tooltip.style.display = "none"; }});

canvas.addEventListener("click", (ev) => {{
  const rect = canvas.getBoundingClientRect();
  const scaleX = canvas.width / rect.width, scaleY = canvas.height / rect.height;
  const pad = 22, cellW = (canvas.width - 2 * pad) / 10;
  const c = Math.floor(((ev.clientX - rect.left) * scaleX - pad) / cellW);
  const r = Math.floor(((ev.clientY - rect.top) * scaleY - pad) / cellW);
  if (r < 0 || r >= 10 || c < 0 || c >= 10) return;

  if (mode === "surge") {{
    cellOverrides[r][c].depthDelta += 14.0;
  }} else if (mode === "block") {{
    cellOverrides[r][c].blocked = !cellOverrides[r][c].blocked;
  }} else if (mode === "desilt") {{
    cellOverrides[r][c].desilted = !cellOverrides[r][c].desilted;
  }}
  renderAll();
}});

initSelectors();
renderAll();
</script>
</body>
</html>"""

    st.iframe(html, width="stretch", height=height)
