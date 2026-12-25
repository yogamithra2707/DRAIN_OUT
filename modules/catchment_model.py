"""Velachery 30-node physics + XGBoost engine projected onto a 10x10 command-centre grid."""

from typing import Dict, Any, List, Optional, Tuple
import math
import networkx as nx
import numpy as np
import pandas as pd

from modules.velachery_engine import get_velachery_predictor

GRID_ROWS = 10
GRID_COLS = 10

# Geographic bounding box framing Velachery (Guindy North -> Pallikaranai South)
LAT_MAX = 12.9960
LAT_MIN = 12.9610
LON_MIN = 80.2100
LON_MAX = 80.2350
IDW_SMOOTHING_M = 80.0  # Keeps cell depths sharp around real junctions without singularities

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
        "description": "Long-duration monsoon rain testing trunk-conduit capacity across Velachery.",
    },
    "Flash Surge + Tide Lock": {
        "peak_rain_mm_hr": 98.0,
        "peak_time_min": 60.0,
        "spread_min": 40.0,
        "storm_speed_kmh": 14.0,
        "storm_dir_deg": 115,
        "storm_dir_label": "ESE",
        "outfall_efficiency": 0.58,
        "description": "Heavy storm paired with Pallikaranai/Lake tide-lock throttling outfall exit (58%).",
    },
}

# 8 real Velachery road hubs placed at their projected GeoJSON coordinates
LANDMARK_DEFS: List[Tuple[str, str, str, str]] = [
    ("Phoenix Marketcity", "VEL_N02", "P", "Phoenix Marketcity (NW)"),
    ("Taramani Link Rd", "VEL_N07", "T", "Taramani Link Rd (NE)"),
    ("100ft Bypass N", "VEL_N08", "B", "100ft Bypass Rd N"),
    ("Vijayanagar Bus Stand", "VEL_N09", "V", "Vijayanagar Bus Stand"),
    ("Velachery MRTS", "VEL_N17", "M", "Velachery MRTS (E)"),
    ("Kaiveli Junction", "VEL_N20", "K", "Kaiveli Junction (S)"),
    ("Velachery Lake", "VEL_N28", "L", "Velachery Lake (SW)"),
    ("Pallikaranai Outfall", "VEL_N29", "O", "Pallikaranai Outfall (SE)"),
]

# Arterial & bypass corridors (first token stays short & distinct for canvas labels)
STREET_EDGES: List[Tuple[str, str, str, float]] = [
    ("Phoenix Marketcity", "Taramani Link Rd", "N-Taramani Link Rd", 4.1),
    ("Phoenix Marketcity", "100ft Bypass N", "Checkpost-Bypass Link", 2.8),
    ("Phoenix Marketcity", "Vijayanagar Bus Stand", "Velachery-Main Rd N", 3.6),
    ("Taramani Link Rd", "Velachery MRTS", "Taramani-MRTS Corridor", 3.4),
    ("Taramani Link Rd", "Vijayanagar Bus Stand", "BabyNagar Main Rd", 3.8),
    ("100ft Bypass N", "Vijayanagar Bus Stand", "100ft-Vijayanagar Link", 2.3),
    ("Vijayanagar Bus Stand", "Velachery MRTS", "MRTS-Cross Rd", 4.2),
    ("100ft Bypass N", "Velachery Lake", "100ft-Bypass South", 4.5),
    ("Vijayanagar Bus Stand", "Kaiveli Junction", "Velachery-Main Rd S", 3.2),
    ("Velachery MRTS", "Pallikaranai Outfall", "MRTS-Feeder Canal Rd", 3.9),
    ("Velachery Lake", "Kaiveli Junction", "Lake-Bund Rd", 3.0),
    ("Kaiveli Junction", "Pallikaranai Outfall", "Pallikaranai-Entry Rd", 2.7),
]

# 6 field reference stations (includes VEL_N24 terrain_fallback node)
STATION_DEFS: List[Tuple[str, str, str]] = [
    ("VEL_N02", "P", "Phoenix Marketcity"),
    ("VEL_N07", "T", "Taramani Link Rd"),
    ("VEL_N09", "V", "Vijayanagar Bus Stand"),
    ("VEL_N17", "M", "Velachery MRTS"),
    ("VEL_N20", "K", "Kaiveli Junction"),
    ("VEL_N24", "R", "Ram Nagar S (FB)"),
]

# 6 major Velachery trunk conduits displayed in the gauge panel
KEY_TRUNK_PIPES: List[Tuple[str, str]] = [
    ("VEL_E07", "Checkpost → Vijayanagar"),
    ("VEL_E14", "Vijayanagar → VGP Selva"),
    ("VEL_E20", "100ft Bypass C → S"),
    ("VEL_E22", "VGP Selva → Kaiveli"),
    ("VEL_E30", "Kaiveli → Pallikaranai"),
    ("VEL_E37", "Pallikaranai Main Outfall"),
]


def _latlon_to_grid(lat: float, lon: float) -> Tuple[float, float]:
    """Project real Velachery (lat, lon) onto the 10x10 grid index space."""
    row_f = ((LAT_MAX - lat) / (LAT_MAX - LAT_MIN)) * GRID_ROWS - 0.5
    col_f = ((lon - LON_MIN) / (LON_MAX - LON_MIN)) * GRID_COLS - 0.5
    return (
        round(float(np.clip(row_f, 0.15, GRID_ROWS - 1.15)), 2),
        round(float(np.clip(col_f, 0.15, GRID_COLS - 1.15)), 2),
    )


def _build_idw_matrix(G: nx.DiGraph, node_ids: List[str]) -> np.ndarray:
    """Precompute a normalized (100 x 30) Inverse Distance Weighting matrix."""
    n_cells = GRID_ROWS * GRID_COLS
    n_nodes = len(node_ids)
    weights = np.zeros((n_cells, n_nodes), dtype=float)
    cos_lat = math.cos(math.radians(12.98))

    node_lats = np.array([G.nodes[nid]["lat"] for nid in node_ids], dtype=float)
    node_lons = np.array([G.nodes[nid]["lon"] for nid in node_ids], dtype=float)

    for r in range(GRID_ROWS):
        cell_lat = LAT_MAX - ((r + 0.5) / GRID_ROWS) * (LAT_MAX - LAT_MIN)
        for c in range(GRID_COLS):
            cell_lon = LON_MIN + ((c + 0.5) / GRID_COLS) * (LON_MAX - LON_MIN)
            dy_m = (cell_lat - node_lats) * 111_320.0
            dx_m = (cell_lon - node_lons) * 111_320.0 * cos_lat
            dist2 = dx_m ** 2 + dy_m ** 2
            w = 1.0 / (dist2 + IDW_SMOOTHING_M ** 2)
            weights[r * GRID_COLS + c, :] = w / w.sum()

    return weights


def _build_street_nodes(G: nx.DiGraph) -> Dict[str, Dict[str, Any]]:
    nodes: Dict[str, Dict[str, Any]] = {}
    for name, nid, pin, label in LANDMARK_DEFS:
        nd = G.nodes[nid]
        row_f, col_f = _latlon_to_grid(nd["lat"], nd["lon"])
        nodes[name] = {
            "node_id": nid,
            "row": row_f,
            "col": col_f,
            "pin": pin,
            "label": label,
        }
    return nodes


def _sample_edge_depth(
    depth_cm_grid: np.ndarray,
    street_nodes: Dict[str, Dict[str, Any]],
    u: str,
    v: str,
) -> float:
    """Compute maximum water depth (cm) sampled along a Velachery road corridor."""
    r0, c0 = street_nodes[u]["row"], street_nodes[u]["col"]
    r1, c1 = street_nodes[v]["row"], street_nodes[v]["col"]
    samples = []
    for alpha in np.linspace(0.0, 1.0, 7):
        rr = int(np.clip(round(r0 + alpha * (r1 - r0)), 0, GRID_ROWS - 1))
        cc = int(np.clip(round(c0 + alpha * (c1 - c0)), 0, GRID_COLS - 1))
        samples.append(float(depth_cm_grid[rr, cc]))
    return round(max(samples), 1)


def compute_safe_route(
    depth_cm_grid: np.ndarray,
    street_nodes: Optional[Dict[str, Dict[str, Any]]] = None,
    origin: str = "Phoenix Marketcity",
    destination: str = "Kaiveli Junction",
    vehicle: str = "Car",
) -> Dict[str, Any]:
    """Find the fastest passable route across Velachery avoiding flooded corridors."""
    if street_nodes is None:
        street_nodes = _build_street_nodes(get_velachery_predictor().graph)

    thresholds = {"Car": 25.0, "Ambulance": 30.0, "Rescue Truck": 45.0}
    pass_limit = thresholds.get(vehicle, 25.0)

    g = nx.Graph()
    closed_roads = []
    road_rows = []

    for u, v, road_name, base_time in STREET_EDGES:
        max_depth = _sample_edge_depth(depth_cm_grid, street_nodes, u, v)
        is_closed = max_depth > pass_limit
        if is_closed:
            closed_roads.append({"road": road_name, "u": u, "v": v, "depth_cm": max_depth})
        else:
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
            "corridor_roads": "At destination",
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


def simulate_catchment_timeline(
    scenario_name: str = "Standard Rainfall (100 min)",
    edge_blockages: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Simulate a 6-hour (0–360 min) Velachery storm timeline using real DAG physics + XGBoost."""
    predictor = get_velachery_predictor()
    from generate_dataset import extract_feature_rows  # noqa: E402

    cfg = STORM_SCENARIOS.get(scenario_name, next(iter(STORM_SCENARIOS.values())))
    G = predictor.graph
    node_ids = list(G.nodes())
    topo_order = list(nx.topological_sort(G))
    street_nodes = _build_street_nodes(G)
    W = _build_idw_matrix(G, node_ids)

    # Real IDW-projected Velachery elevation DEM (Guindy 13.8m -> Pallikaranai 4.4m)
    elev_vec = np.array([G.nodes[nid]["elevation_m"] for nid in node_ids], dtype=float)
    dem = np.round((W @ elev_vec).reshape(GRID_ROWS, GRID_COLS), 1)

    # Clamp edge blockages strictly to [0.0, 0.99]
    blockages = {
        eid: min(max(float(val), 0.0), 0.99)
        for eid, val in (edge_blockages or {}).items()
    }

    edge_lookup = {d["edge_id"]: (u, v, d) for u, v, d in G.edges(data=True)}

    dt_sec = 300.0
    dt_min = 5
    times_min = list(range(0, 365, dt_min))  # 73 frames (0..360 min)

    ponded_vol_m3 = {n: 0.0 for n in topo_order}
    cum_rain_m3 = 0.0
    cum_outfall_m3 = 0.0

    peak_rain = cfg["peak_rain_mm_hr"]
    t_peak = cfg["peak_time_min"]
    spread = cfg["spread_min"]
    out_eff = cfg["outfall_efficiency"]

    step_records: List[Dict[str, Any]] = []
    all_ml_rows: List[Dict[str, Any]] = []

    for t_min in times_min:
        temporal_env = (
            math.exp(-((t_min - t_peak) ** 2) / (2.0 * (spread ** 2))) if t_min > 0 else 0.0
        )
        if 10 <= t_min <= 220:
            temporal_env = max(temporal_env, 0.08 * math.sin(math.pi * t_min / 220.0))
        frame_rain = round(peak_rain * temporal_env, 2) if t_min > 0 else 0.0
        rain_m_s = max(0.0, frame_rain) / 3_600_000.0

        # Smooth visual radar plume centered on the moving storm track
        storm_r = 2.0 + 6.0 * (t_min / 360.0)
        storm_c = 1.5 + 7.0 * (t_min / 360.0)
        rain_grid = np.zeros((GRID_ROWS, GRID_COLS), dtype=float)
        if frame_rain > 0.0:
            raw_spatial = np.zeros((GRID_ROWS, GRID_COLS), dtype=float)
            for r in range(GRID_ROWS):
                for c in range(GRID_COLS):
                    raw_spatial[r, c] = 0.68 + 0.42 * math.exp(
                        -((r - storm_r) ** 2 + (c - storm_c) ** 2) / 18.0
                    )
            rain_grid = np.round(frame_rain * (raw_spatial / raw_spatial.mean()), 2)

        # Single 5-minute mass-balance step across the 30-node Velachery DAG
        step_pipe_inflow = {n: 0.0 for n in topo_order}
        step_node_qin = {n: 0.0 for n in topo_order}
        step_node_qout = {n: 0.0 for n in topo_order}
        step_edge_flow = {d["edge_id"]: 0.0 for _, _, d in G.edges(data=True)}
        step_rain_vol = 0.0
        step_outfall_vol = 0.0

        for n in topo_order:
            node = G.nodes[n]
            q_local = node["runoff_coeff_c"] * rain_m_s * node["catchment_area_m2"]
            q_in = q_local + step_pipe_inflow[n]
            q_demand = q_in + (ponded_vol_m3[n] / dt_sec)

            out_edges = list(G.out_edges(n, data=True))
            if node["is_outfall"] or not out_edges:
                outfall_cap = 15.0 * out_eff
                q_out = min(q_demand, outfall_cap)
                step_outfall_vol += q_out * dt_sec
            else:
                eff_caps = []
                for _, v, edata in out_edges:
                    eid = edata["edge_id"]
                    b = blockages.get(eid, edata.get("blockage_factor", 0.0))
                    q_cap = edata["max_flow_capacity_m3s"] * (1.0 - b)
                    eff_caps.append((v, eid, q_cap))

                total_cap = sum(cap for _, _, cap in eff_caps)
                q_out = min(q_demand, total_cap)

                if total_cap > 0.0 and q_out > 0.0:
                    for v, eid, q_cap in eff_caps:
                        q_edge = q_out * (q_cap / total_cap)
                        step_pipe_inflow[v] += q_edge
                        step_edge_flow[eid] = q_edge

            new_vol = max(0.0, ponded_vol_m3[n] + (q_in - q_out) * dt_sec)
            ponded_vol_m3[n] = new_vol
            step_rain_vol += q_local * dt_sec
            step_node_qin[n] = q_in
            step_node_qout[n] = q_out

        cum_rain_m3 += step_rain_vol
        cum_outfall_m3 += step_outfall_vol

        depth_by_node = {
            n: round((ponded_vol_m3[n] / G.nodes[n]["surface_storage_area_m2"]) * 100.0, 2)
            for n in node_ids
        }

        # Queue feature rows for ONE batched XGBoost inference across all 73 frames
        eff_dur = min(120, max(30, int(t_min)))
        rows = extract_feature_rows(G, predictor.static_feats, frame_rain, eff_dur, blockages)
        all_ml_rows.extend(rows)

        step_records.append({
            "t_min": t_min,
            "frame_rain": frame_rain,
            "rain_grid": rain_grid,
            "depth_by_node": depth_by_node,
            "step_edge_flow": step_edge_flow,
            "step_node_qin": step_node_qin,
            "step_node_qout": step_node_qout,
            "cum_rain_m3": cum_rain_m3,
            "surf_total_m3": float(sum(ponded_vol_m3.values())),
            "cum_outfall_m3": cum_outfall_m3,
        })

    # Single batched XGBoost prediction call (73 * 30 = 2,190 rows)
    df_all = pd.DataFrame(all_ml_rows)
    xgb_preds = np.clip(predictor.depth_model.predict(df_all[predictor.feature_cols]), 0.0, None)
    n_nodes = len(node_ids)

    frames: List[Dict[str, Any]] = []
    for idx, rec in enumerate(step_records):
        t_min = rec["t_min"]
        frame_rain = rec["frame_rain"]
        depth_by_node = rec["depth_by_node"]

        if t_min == 0:
            xgb_by_node = {nid: 0.0 for nid in node_ids}
        else:
            slice_start = idx * n_nodes
            slice_rows = all_ml_rows[slice_start : slice_start + n_nodes]
            slice_preds = xgb_preds[slice_start : slice_start + n_nodes]
            xgb_by_node = {
                r["node_id"]: round(float(p), 2) for r, p in zip(slice_rows, slice_preds)
            }

        phys_vec = np.array([depth_by_node[nid] for nid in node_ids], dtype=float)
        xgb_vec = np.array([xgb_by_node[nid] for nid in node_ids], dtype=float)

        depth_cm_grid = np.round((W @ phys_vec).reshape(GRID_ROWS, GRID_COLS), 1)
        model_depth_grid = np.round((W @ xgb_vec).reshape(GRID_ROWS, GRID_COLS), 1)
        corr_grid = np.round(model_depth_grid - depth_cm_grid, 2)

        mae_cm = float(np.mean(np.abs(xgb_vec - phys_vec)))
        ml_agreement_pct = round(max(0.0, 100.0 - mae_cm * 1.5), 1)

        surf_total_m3 = rec["surf_total_m3"]
        cum_rain_val = rec["cum_rain_m3"]
        cum_out_val = rec["cum_outfall_m3"]
        residual_m3 = round(cum_rain_val - (surf_total_m3 + cum_out_val), 2)

        # 6 key Velachery trunk conduits mapped cleanly into the gauge card format
        tank_list = []
        surcharging_count = 0
        for eid, label in KEY_TRUNK_PIPES:
            u, _, edata = edge_lookup[eid]
            b = blockages.get(eid, 0.0)
            eff_cap = max(edata["max_flow_capacity_m3s"] * (1.0 - b), 1e-6)
            q_edge = rec["step_edge_flow"][eid]
            util = min(100.0, (q_edge / eff_cap) * 100.0)
            u_depth = depth_by_node[u]

            if util >= 90.0 or u_depth >= 25.0:
                t_status = "SURCHARGING"
                surcharging_count += 1
            elif util >= 75.0 or u_depth >= 10.0:
                t_status = "NEAR_CAPACITY"
            else:
                t_status = "CONDUIT CLEAR"

            tank_list.append({
                "id": eid,
                "name": label + (" [BLK]" if b > 0 else ""),
                "vol_m3": round(q_edge * dt_sec, 1),
                "capacity_m3": round(eff_cap * dt_sec, 1),
                "utilization_pct": round(util, 1),
                "inflow_ls": round(rec["step_node_qin"][u] * 1000.0, 1),
                "outflow_ls": round(q_edge * 1000.0, 1),
                "spill_ls": round(max(0.0, rec["step_node_qin"][u] - rec["step_node_qout"][u]) * 1000.0, 1),
                "stage_cm": round(u_depth, 1),
                "status": t_status,
            })

        # 6 field reference stations (drift_cm shows live XGB - Physics difference)
        stations_list = []
        for nid, pin, sname in STATION_DEFS:
            nd = G.nodes[nid]
            row_f, col_f = _latlon_to_grid(nd["lat"], nd["lon"])
            stations_list.append({
                "id": nid,
                "pin": pin,
                "name": sname,
                "row": int(np.clip(round(row_f), 0, GRID_ROWS - 1)),
                "col": int(np.clip(round(col_f), 0, GRID_COLS - 1)),
                "drift_cm": round(xgb_by_node[nid] - depth_by_node[nid], 1),
                "water_cm": round(depth_by_node[nid], 1),
                "health": "FALLBACK" if nd.get("data_source") == "terrain_fallback" else "ONLINE",
            })

        default_route = compute_safe_route(
            depth_cm_grid,
            street_nodes=street_nodes,
            origin="Phoenix Marketcity",
            destination="Kaiveli Junction",
            vehicle="Car",
        )

        max_depth = float(depth_cm_grid.max())
        mean_depth = float(depth_cm_grid.mean())
        prev_rain = float(frames[-1]["mean_rain_mm_hr"]) if frames else 0.0
        convective_growth = round((frame_rain - prev_rain) * (60.0 / dt_min), 1)

        if max_depth >= 25.0 or surcharging_count >= 2:
            op_status = "Critical Surge"
        elif max_depth >= 10.0 or len(default_route["closed_roads"]) > 0:
            op_status = "Advisory Alert"
        else:
            op_status = "Normal Operations"

        frames.append({
            "t_min": t_min,
            "op_status": op_status,
            "max_depth_cm": round(max_depth, 1),
            "mean_depth_cm": round(mean_depth, 1),
            "depth_range_str": f"{round(float(depth_cm_grid.min()), 1)} - {round(max_depth, 1)} cm",
            "mean_rain_mm_hr": round(frame_rain, 1),
            "peak_rain_mm_hr": round(float(rec["rain_grid"].max()), 1),
            "convective_growth_mm_h2": convective_growth,
            "rain_confidence_pct": round(max(78.0, 96.0 - (t_min / 360.0) * 14.0), 1),
            "ml_confidence_pct": ml_agreement_pct,
            "depth_grid": depth_cm_grid.tolist(),
            "model_depth_grid": model_depth_grid.tolist(),
            "corr_grid": corr_grid.tolist(),
            "rain_grid": rec["rain_grid"].tolist(),
            "tanks": tank_list,
            "stations": stations_list,
            "route": default_route,
            "water_balance": {
                "rain_inflow_m3": round(cum_rain_val, 2),
                "surface_change_m3": round(surf_total_m3, 2),
                "drain_storage_m3": 0.0,
                "conduit_outflow_m3": round(cum_out_val, 2),
                "residual_m3": residual_m3,
            },
        })

    return {
        "scenario": scenario_name,
        "config": cfg,
        "dem": dem.tolist(),
        "times_min": times_min,
        "default_origin": "Phoenix Marketcity",
        "default_destination": "Kaiveli Junction",
        "street_nodes": street_nodes,
        "street_edges": [{"u": u, "v": v, "name": n, "base_time": bt} for u, v, n, bt in STREET_EDGES],
        "frames": frames,
    }