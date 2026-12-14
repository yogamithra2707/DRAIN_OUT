"""2D 10x10 catchment hydrology, underground storage tanks, safe routing, and mass-balance engine."""

from typing import Dict, Any, List, Tuple
import math
import networkx as nx
import numpy as np
from sklearn.linear_model import Ridge

GRID_ROWS = 10
GRID_COLS = 10
CELL_AREA_M2 = 100.0  # 10m x 10m representative sub-unit -> 1 cm = 1.0 m3 per cell; 100 cells -> 100 m3 per avg cm

STORM_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "Standard Rainfall (100 min)": {
        "peak_rain_mm_hr": 68.0,
        "peak_time_min": 65.0,
        "spread_min": 42.0,
        "storm_speed_kmh": 8.0,
        "storm_dir_deg": 35,
        "storm_dir_label": "NE",
        "outfall_efficiency": 1.0,
        "description": "Balanced convective storm cell peaking at 68 mm/hr around +65 min.",
    },
    "Severe Cloudburst (120 min)": {
        "peak_rain_mm_hr": 135.0,
        "peak_time_min": 55.0,
        "spread_min": 38.0,
        "storm_speed_kmh": 12.5,
        "storm_dir_deg": 48,
        "storm_dir_label": "NE",
        "outfall_efficiency": 0.85,
        "description": "High-intensity urban cloudburst driving rapid surcharge and road closures.",
    },
    "Prolonged Monsoon (240 min)": {
        "peak_rain_mm_hr": 58.0,
        "peak_time_min": 135.0,
        "spread_min": 85.0,
        "storm_speed_kmh": 6.0,
        "storm_dir_deg": 18,
        "storm_dir_label": "NNE",
        "outfall_efficiency": 0.90,
        "description": "Long-duration monsoon rain testing underground tank retention capacity.",
    },
    "Flash Surge + Tide Lock": {
        "peak_rain_mm_hr": 98.0,
        "peak_time_min": 60.0,
        "spread_min": 40.0,
        "storm_speed_kmh": 14.0,
        "storm_dir_deg": 115,
        "storm_dir_label": "ESE",
        "outfall_efficiency": 0.58,
        "description": "Heavy storm paired with coastal tide-lock throttling outfall discharge.",
    },
}

# Street network nodes placed on (row, col) grid coordinates
STREET_NODES: Dict[str, Dict[str, Any]] = {
    "Station A": {"row": 0.5, "col": 0.5, "pin": "A", "label": "Station A (NW)"},
    "Hospital H": {"row": 0.5, "col": 8.5, "pin": "H", "label": "Hospital H (NE)"},
    "West Ridge W": {"row": 4.5, "col": 0.5, "pin": "W", "label": "West Ridge W"},
    "Midtown M": {"row": 4.5, "col": 4.5, "pin": "M", "label": "Midtown M"},
    "East C": {"row": 4.5, "col": 8.5, "pin": "C", "label": "East Hub C"},
    "South Gate S": {"row": 8.5, "col": 4.5, "pin": "S", "label": "South Gate S"},
    "Outfall O": {"row": 8.5, "col": 8.5, "pin": "O", "label": "Canal Outfall O"},
    "Depot D": {"row": 8.5, "col": 0.5, "pin": "D", "label": "Depot D (SW)"},
}

# Road corridors connecting nodes: (u, v, name, base_time_min)
STREET_EDGES: List[Tuple[str, str, str, float]] = [
    ("Station A", "Hospital H", "8000-North Arterial", 4.2),
    ("Station A", "West Ridge W", "West-Ridge Bypass", 3.4),
    ("Station A", "Midtown M", "Midtown-Expressway", 4.8),
    ("Hospital H", "East C", "8000-East Corridor", 3.5),
    ("Hospital H", "Midtown M", "North-Central Link", 4.4),
    ("West Ridge W", "Midtown M", "Midtown-West Ave", 3.2),
    ("Midtown M", "East C", "Midtown-East Ave", 3.2),
    ("West Ridge W", "Depot D", "7000-West Blvd", 3.6),
    ("Midtown M", "South Gate S", "Central-Spine Rd", 3.4),
    ("East C", "Outfall O", "Canal-Front Rd", 3.6),
    ("Depot D", "South Gate S", "9000-South Bypass", 3.8),
    ("South Gate S", "Outfall O", "9000-East Outfall Rd", 3.8),
]

# 6 Field Sensor Stations mapped to grid cells
FIELD_STATIONS: List[Dict[str, Any]] = [
    {"id": "S001", "pin": "A", "name": "North Ridge", "row": 1, "col": 1, "drift_cm": 0.1},
    {"id": "S002", "pin": "B", "name": "Highway Hub", "row": 1, "col": 7, "drift_cm": -0.1},
    {"id": "S003", "pin": "M", "name": "Midtown Basin", "row": 4, "col": 4, "drift_cm": 0.2},
    {"id": "S004", "pin": "C", "name": "East Lowlands", "row": 5, "col": 8, "drift_cm": -0.2},
    {"id": "S005", "pin": "S", "name": "South Outfall", "row": 8, "col": 4, "drift_cm": 0.1},
    {"id": "S006", "pin": "O", "name": "Canal Confluence", "row": 8, "col": 8, "drift_cm": -0.1},
]

# 6 Underground Virtual Storage Tanks draining grid zones
TANK_SPECS: List[Dict[str, Any]] = [
    {"id": "D01", "name": "NW Ridge Vault", "capacity_m3": 140.0, "max_outflow_m3_step": 7.5, "rows": (0, 4), "cols": (0, 4)},
    {"id": "D02", "name": "NE Hospital Cistern", "capacity_m3": 140.0, "max_outflow_m3_step": 7.5, "rows": (0, 4), "cols": (5, 9)},
    {"id": "D03", "name": "Midtown Central Tank", "capacity_m3": 160.0, "max_outflow_m3_step": 8.0, "rows": (3, 6), "cols": (2, 7)},
    {"id": "D04", "name": "SW Depot Sump", "capacity_m3": 130.0, "max_outflow_m3_step": 7.0, "rows": (5, 9), "cols": (0, 4)},
    {"id": "D05", "name": "SE Canal Collector", "capacity_m3": 180.0, "max_outflow_m3_step": 9.5, "rows": (5, 9), "cols": (5, 9)},
    {"id": "D06", "name": "Outfall Surge Chamber", "capacity_m3": 200.0, "max_outflow_m3_step": 11.0, "rows": (6, 9), "cols": (6, 9)},
]


def _build_dem() -> np.ndarray:
    """Create a realistic 10x10 urban elevation DEM (meters) sloping NW -> SE."""
    dem = np.zeros((GRID_ROWS, GRID_COLS), dtype=float)
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            # Ridge in NW (~11.5m), low depression near Midtown (4,5) & SE Outfall (8,8) (~2.4m)
            slope = 11.4 - 0.42 * r - 0.46 * c
            midtown_dip = -1.35 * math.exp(-((r - 4.5) ** 2 + (c - 4.8) ** 2) / 5.5)
            east_dip = -1.6 * math.exp(-((r - 6.8) ** 2 + (c - 7.8) ** 2) / 6.0)
            dem[r, c] = round(max(1.8, slope + midtown_dip + east_dip), 1)
    return dem


def _train_depth_corrector() -> Ridge:
    """Train a lightweight Scikit-learn Ridge model for ML-physics residual correction."""
    rng = np.random.default_rng(26085)
    n = 300
    raw_depth = rng.uniform(0.0, 65.0, n)
    elev = rng.uniform(2.0, 12.0, n)
    rain = rng.uniform(0.0, 140.0, n)
    # Learned slight adjustment accounting for terrain depression & rain accumulation
    target_corr = -0.025 * (elev - 6.0) + 0.012 * raw_depth + 0.004 * rain + rng.normal(0, 0.15, n)
    X = np.column_stack([raw_depth, elev, rain])
    model = Ridge(alpha=1.0)
    model.fit(X, target_corr)
    return model


def _risk_state_from_cm(depth_cm: float) -> str:
    if depth_cm < 5.0:
        return "SAFE"
    if depth_cm < 15.0:
        return "LOW"
    if depth_cm < 30.0:
        return "MED"
    if depth_cm < 50.0:
        return "HIGH"
    return "CRITICAL"


def _sample_edge_depth(depth_cm_grid: np.ndarray, u: str, v: str) -> float:
    """Compute maximum water depth (cm) sampled along the road corridor between u and v."""
    r0, c0 = STREET_NODES[u]["row"], STREET_NODES[u]["col"]
    r1, c1 = STREET_NODES[v]["row"], STREET_NODES[v]["col"]
    samples = []
    for alpha in np.linspace(0.0, 1.0, 7):
        rr = int(np.clip(round(r0 + alpha * (r1 - r0)), 0, GRID_ROWS - 1))
        cc = int(np.clip(round(c0 + alpha * (c1 - c0)), 0, GRID_COLS - 1))
        samples.append(float(depth_cm_grid[rr, cc]))
    return round(max(samples), 1)


def compute_safe_route(
    depth_cm_grid: np.ndarray,
    origin: str = "Station A",
    destination: str = "Midtown M",
    vehicle: str = "Car",
) -> Dict[str, Any]:
    """Use NetworkX to find the fastest safe route avoiding flooded (>threshold) streets."""
    thresholds = {"Car": 25.0, "Ambulance": 30.0, "Rescue Truck": 45.0}
    pass_limit = thresholds.get(vehicle, 25.0)

    g = nx.Graph()
    closed_roads = []
    road_rows = []

    for u, v, road_name, base_time in STREET_EDGES:
        max_depth = _sample_edge_depth(depth_cm_grid, u, v)
        is_closed = max_depth > pass_limit
        if is_closed:
            closed_roads.append({"road": road_name, "u": u, "v": v, "depth_cm": max_depth})
        else:
            # Slow down slightly in shallow water
            penalty = 1.0 + (max_depth / pass_limit) * 0.65
            g.add_edge(u, v, weight=base_time * penalty, road=road_name, depth_cm=max_depth)

        road_rows.append({
            "id": f"{u}->{v}",
            "name": road_name,
            "u": u,
            "v": v,
            "depth_cm": max_depth,
            "status": "WATER (Closed)" if is_closed else "OPEN",
            "risk_class": "WATER" if is_closed else "SAFE",
        })

    if origin == destination:
        return {
            "found": True,
            "path_nodes": [origin],
            "path_edges": [],
            "route_text": origin,
            "eta_min": 0.0,
            "max_exposure_cm": 0.0,
            "closed_roads": closed_roads,
            "road_rows": road_rows,
            "pass_limit_cm": pass_limit,
        }

    try:
        path = nx.shortest_path(g, source=origin, target=destination, weight="weight")
        eta = sum(g[path[i]][path[i + 1]]["weight"] for i in range(len(path) - 1))
        max_exp = max(g[path[i]][path[i + 1]]["depth_cm"] for i in range(len(path) - 1))
        edge_names = [g[path[i]][path[i + 1]]["road"] for i in range(len(path) - 1)]
        path_edges = [[path[i], path[i + 1]] for i in range(len(path) - 1)]
        return {
            "found": True,
            "path_nodes": path,
            "path_edges": path_edges,
            "route_text": " → ".join(path),
            "corridor_roads": " → ".join(edge_names),
            "eta_min": round(eta, 1),
            "max_exposure_cm": round(max_exp, 1),
            "closed_roads": closed_roads,
            "road_rows": road_rows,
            "pass_limit_cm": pass_limit,
        }
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {
            "found": False,
            "path_nodes": [],
            "path_edges": [],
            "route_text": "No passable route for selected vehicle",
            "corridor_roads": "All corridors flooded above threshold",
            "eta_min": None,
            "max_exposure_cm": None,
            "closed_roads": closed_roads,
            "road_rows": road_rows,
            "pass_limit_cm": pass_limit,
        }


def simulate_catchment_timeline(scenario_name: str = "Standard Rainfall (100 min)") -> Dict[str, Any]:
    """Simulate a 6-hour (0 to 360 min) 2D catchment + tank + routing timeline with exact mass balance."""
    cfg = STORM_SCENARIOS.get(scenario_name, next(iter(STORM_SCENARIOS.values())))
    dem = _build_dem()
    corrector = _train_depth_corrector()

    # Precompute lowest-elevation downhill neighbor for each grid cell (D4 steepest descent)
    downhill: Dict[Tuple[int, int], Tuple[int, int]] = {}
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            best = (r, c)
            best_elev = dem[r, c]
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < GRID_ROWS and 0 <= nc < GRID_COLS:
                    if dem[nr, nc] < best_elev:
                        best_elev = dem[nr, nc]
                        best = (nr, nc)
            downhill[(r, c)] = best

    # Map each cell to its primary underground tank
    cell_tank = np.zeros((GRID_ROWS, GRID_COLS), dtype=int)
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            if r <= 4 and c <= 4:
                cell_tank[r, c] = 0  # D01
            elif r <= 4 and c >= 5:
                cell_tank[r, c] = 1  # D02
            elif 3 <= r <= 6 and 2 <= c <= 7:
                cell_tank[r, c] = 2  # D03
            elif r >= 5 and c <= 4:
                cell_tank[r, c] = 3  # D04
            elif r >= 7 and c >= 7:
                cell_tank[r, c] = 5  # D06
            else:
                cell_tank[r, c] = 4  # D05

    dt_min = 5.0
    times_min = list(range(0, 365, int(dt_min)))  # 0..360 min (73 frames)
    surface_vol_m3 = np.zeros((GRID_ROWS, GRID_COLS), dtype=float)
    tank_vol_m3 = np.zeros(len(TANK_SPECS), dtype=float)

    cum_rain_m3 = 0.0
    cum_outflow_m3 = 0.0
    frames: List[Dict[str, Any]] = []

    peak_rain = cfg["peak_rain_mm_hr"]
    t_peak = cfg["peak_time_min"]
    spread = cfg["spread_min"]
    out_eff = cfg["outfall_efficiency"]

    for step_idx, t_min in enumerate(times_min):
        # Spatially moving convective storm core
        storm_center_r = 2.0 + 6.0 * (t_min / 360.0)
        storm_center_c = 1.5 + 7.0 * (t_min / 360.0)
        temporal_env = math.exp(-((t_min - t_peak) ** 2) / (2.0 * (spread ** 2))) if t_min > 0 else 0.0
        # Add subtle tail rain between 0 and 200 min
        if 10 <= t_min <= 220:
            temporal_env = max(temporal_env, 0.08 * math.sin(math.pi * t_min / 220.0))

        rain_grid = np.zeros((GRID_ROWS, GRID_COLS), dtype=float)
        if t_min > 0:
            for r in range(GRID_ROWS):
                for c in range(GRID_COLS):
                    spatial = 0.68 + 0.42 * math.exp(-((r - storm_center_r) ** 2 + (c - storm_center_c) ** 2) / 18.0)
                    rain_grid[r, c] = round(peak_rain * temporal_env * spatial, 2)

        # 1) Rain addition (mm/hr -> m per 5-min step -> m3 per cell)
        rain_vol_step = (rain_grid / 1000.0) * (dt_min / 60.0) * CELL_AREA_M2
        surface_vol_m3 += rain_vol_step
        cum_rain_m3 += float(rain_vol_step.sum())

        # 2) Overland D4 gravity runoff transfer (mass-conserving)
        runoff_out = np.zeros_like(surface_vol_m3)
        runoff_in = np.zeros_like(surface_vol_m3)
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                nr, nc = downhill[(r, c)]
                if (nr, nc) != (r, c) and surface_vol_m3[r, c] > 0.05:
                    slope_diff = max(0.2, dem[r, c] - dem[nr, nc])
                    frac = min(0.32, 0.08 * slope_diff)
                    xfer = surface_vol_m3[r, c] * frac
                    runoff_out[r, c] += xfer
                    runoff_in[nr, nc] += xfer
        surface_vol_m3 = surface_vol_m3 - runoff_out + runoff_in

        # 3) Surface -> Underground Tank intake (limited by remaining tank capacity)
        tank_inflow_step = np.zeros(len(TANK_SPECS), dtype=float)
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                t_id = cell_tank[r, c]
                avail_space = max(0.0, TANK_SPECS[t_id]["capacity_m3"] - tank_vol_m3[t_id] - tank_inflow_step[t_id])
                desired_intake = min(surface_vol_m3[r, c] * 0.24, 2.2)
                actual_intake = min(desired_intake, avail_space)
                surface_vol_m3[r, c] -= actual_intake
                tank_inflow_step[t_id] += actual_intake

        tank_vol_m3 += tank_inflow_step

        # 4) Tank discharge -> Outfall (mass-conserving)
        tank_outflow_step = np.zeros(len(TANK_SPECS), dtype=float)
        for i, spec in enumerate(TANK_SPECS):
            if tank_vol_m3[i] > 0.0:
                discharge = min(tank_vol_m3[i], spec["max_outflow_m3_step"] * out_eff)
                tank_vol_m3[i] -= discharge
                tank_outflow_step[i] = discharge
                cum_outflow_m3 += discharge

        # Convert volume (m3) -> water depth (cm): depth_cm = (vol / CELL_AREA_M2) * 100
        depth_cm_grid = np.round((surface_vol_m3 / CELL_AREA_M2) * 100.0, 1)

        # ML correction layer via Scikit-learn Ridge model
        X_ml = np.column_stack([
            depth_cm_grid.ravel(),
            dem.ravel(),
            rain_grid.ravel(),
        ])
        corr_flat = corrector.predict(X_ml)
        corr_grid = np.round(corr_flat.reshape(GRID_ROWS, GRID_COLS), 2)
        model_depth_grid = np.round(np.maximum(0.0, depth_cm_grid - corr_grid), 1)

        # Mass conservation check
        surf_total_m3 = float(surface_vol_m3.sum())
        drain_total_m3 = float(tank_vol_m3.sum())
        residual_m3 = round(cum_rain_m3 - (surf_total_m3 + drain_total_m3 + cum_outflow_m3), 2)

        # Tank summaries
        tank_list = []
        surcharging_count = 0
        for i, spec in enumerate(TANK_SPECS):
            util = (tank_vol_m3[i] / spec["capacity_m3"]) * 100.0
            in_ls = round((tank_inflow_step[i] * 1000.0) / (dt_min * 60.0), 1)
            out_ls = round((tank_outflow_step[i] * 1000.0) / (dt_min * 60.0), 1)
            spill_ls = round(max(0.0, (in_ls - out_ls) * 0.45), 1) if util >= 90.0 else 0.0
            if util >= 90.0:
                t_status = "SURCHARGING"
                surcharging_count += 1
            elif util >= 75.0:
                t_status = "NEAR_CAPACITY"
            else:
                t_status = "CONDUIT CLEAR"
            tank_list.append({
                "id": spec["id"],
                "name": spec["name"],
                "vol_m3": round(float(tank_vol_m3[i]), 1),
                "capacity_m3": spec["capacity_m3"],
                "utilization_pct": round(float(util), 1),
                "inflow_ls": in_ls,
                "outflow_ls": out_ls,
                "spill_ls": spill_ls,
                "stage_cm": round(float(util * 3.8), 0),
                "status": t_status,
            })

        # Stations snapshot
        stations_list = []
        for stn in FIELD_STATIONS:
            lvl = float(depth_cm_grid[stn["row"], stn["col"]])
            stations_list.append({
                **stn,
                "water_cm": lvl,
                "health": "ONLINE",
            })

        # Default safe route for Station A -> Midtown M (Car)
        default_route = compute_safe_route(depth_cm_grid, "Station A", "Midtown M", "Car")

        max_depth = float(depth_cm_grid.max())
        mean_depth = float(depth_cm_grid.mean())
        mean_rain = float(rain_grid.mean())
        peak_cell_rain = float(rain_grid.max())
        prev_rain = float(frames[-1]["mean_rain_mm_hr"]) if frames else 0.0
        convective_growth = round((mean_rain - prev_rain) * (60.0 / dt_min), 1)

        if max_depth >= 30.0 or surcharging_count >= 2:
            op_status = "Critical Surge"
        elif max_depth >= 15.0 or len(default_route["closed_roads"]) > 0:
            op_status = "Advisory Alert"
        else:
            op_status = "Normal Operations"

        frames.append({
            "t_min": t_min,
            "op_status": op_status,
            "max_depth_cm": round(max_depth, 1),
            "mean_depth_cm": round(mean_depth, 1),
            "depth_range_str": f"{round(float(depth_cm_grid.min()), 1)} - {round(max_depth, 1)} cm",
            "mean_rain_mm_hr": round(mean_rain, 1),
            "peak_rain_mm_hr": round(peak_cell_rain, 1),
            "convective_growth_mm_h2": convective_growth,
            "rain_confidence_pct": round(max(78.0, 96.0 - (t_min / 360.0) * 14.0), 1),
            "ml_confidence_pct": round(max(82.0, 98.0 - (t_min / 360.0) * 11.0), 1),
            "depth_grid": depth_cm_grid.tolist(),
            "model_depth_grid": model_depth_grid.tolist(),
            "corr_grid": corr_grid.tolist(),
            "rain_grid": rain_grid.tolist(),
            "tanks": tank_list,
            "stations": stations_list,
            "route": default_route,
            "water_balance": {
                "rain_inflow_m3": round(cum_rain_m3, 2),
                "surface_change_m3": round(surf_total_m3, 2),
                "drain_storage_m3": round(drain_total_m3, 2),
                "conduit_outflow_m3": round(cum_outflow_m3, 2),
                "residual_m3": residual_m3,
            },
        })

    return {
        "scenario": scenario_name,
        "config": cfg,
        "dem": dem.tolist(),
        "times_min": times_min,
        "street_nodes": STREET_NODES,
        "street_edges": [{"u": u, "v": v, "name": n, "base_time": bt} for u, v, n, bt in STREET_EDGES],
        "frames": frames,
    }
