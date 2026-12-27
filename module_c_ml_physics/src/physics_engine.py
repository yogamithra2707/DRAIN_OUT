import json
from pathlib import Path
from typing import Dict, List, Optional
import networkx as nx


def load_drainage_graph(data_dir: Path) -> nx.DiGraph:
    """Load Velachery nodes and edges GeoJSON into a directed NetworkX graph."""
    with open(data_dir / "velachery_nodes.geojson", "r", encoding="utf-8") as f:
        nodes_fc = json.load(f)
    with open(data_dir / "velachery_edges.geojson", "r", encoding="utf-8") as f:
        edges_fc = json.load(f)

    G = nx.DiGraph()
    for feat in nodes_fc["features"]:
        props = dict(feat["properties"])
        lon, lat = feat["geometry"]["coordinates"]
        props["lon"] = lon
        props["lat"] = lat
        G.add_node(props["node_id"], **props)

    for feat in edges_fc["features"]:
        props = dict(feat["properties"])
        G.add_edge(props["from_node_id"], props["to_node_id"], **props)

    return G


def classify_risk(depth_cm: float) -> str:
    """Map street flood depth (cm) to DRAIN OUT operational risk levels."""
    if depth_cm >= 25.0:
        return "HIGH"
    if depth_cm >= 10.0:
        return "MEDIUM"
    return "LOW"


def simulate_storm(
    G: nx.DiGraph,
    rainfall_mm_hr: float,
    duration_min: int = 60,
    dt_sec: int = 300,
    edge_blockages: Optional[Dict[str, float]] = None,
) -> Dict:
    """
    Run Rational Method runoff + time-step mass balance across the directed drainage DAG.
    """
    edge_blockages = edge_blockages or {}
    topo_order: List[str] = list(nx.topological_sort(G))
    num_steps = max(1, (duration_min * 60) // dt_sec)

    # Convert mm/hr -> m/s
    rain_m_s = max(0.0, rainfall_mm_hr) / 3_600_000.0

    ponded_vol_m3 = {n: 0.0 for n in topo_order}
    peak_depth_cm = {n: 0.0 for n in topo_order}
    peak_q_in = {n: 0.0 for n in topo_order}
    peak_q_out = {n: 0.0 for n in topo_order}
    peak_edge_flow = {d["edge_id"]: 0.0 for _, _, d in G.edges(data=True)}

    for _ in range(num_steps):
        step_pipe_inflow = {n: 0.0 for n in topo_order}

        for n in topo_order:
            node = G.nodes[n]

            # 1. Rational Method local runoff: Q = C * I * A (m^3/s)
            q_local = node["runoff_coeff_c"] * rain_m_s * node["catchment_area_m2"]
            q_in = q_local + step_pipe_inflow[n]

            # Total flow seeking exit (new inflow + previously ponded water)
            q_demand = q_in + (ponded_vol_m3[n] / dt_sec)

            out_edges = list(G.out_edges(n, data=True))
            if node["is_outfall"] or not out_edges:
                outfall_cap = 15.0  # Velachery Lake / Pallikaranai Marsh exit capacity (m^3/s)
                q_out = min(q_demand, outfall_cap)
            else:
                # 2. Blockage-adjusted outgoing drain capacities
                eff_caps = []
                for _, v, edata in out_edges:
                    eid = edata["edge_id"]
                    b = edge_blockages.get(eid, edata.get("blockage_factor", 0.0))
                    b = min(max(b, 0.0), 0.99)
                    q_cap = edata["max_flow_capacity_m3s"] * (1.0 - b)
                    eff_caps.append((v, eid, q_cap))

                total_cap = sum(c for _, _, c in eff_caps)
                q_out = min(q_demand, total_cap)

                # Distribute outflow proportionally across outgoing conduits
                if total_cap > 0.0 and q_out > 0.0:
                    for v, eid, q_cap in eff_caps:
                        q_edge = q_out * (q_cap / total_cap)
                        step_pipe_inflow[v] += q_edge
                        if q_edge > peak_edge_flow[eid]:
                            peak_edge_flow[eid] = q_edge

            # 3. Time-step mass balance: dS = (Q_in - Q_out) * dt
            new_vol = max(0.0, ponded_vol_m3[n] + (q_in - q_out) * dt_sec)
            ponded_vol_m3[n] = new_vol

            # 4. Convert ponded volume (m^3) -> street flood depth (cm)
            depth_cm = (new_vol / node["surface_storage_area_m2"]) * 100.0
            if depth_cm > peak_depth_cm[n]:
                peak_depth_cm[n] = depth_cm
            if q_in > peak_q_in[n]:
                peak_q_in[n] = q_in
            if q_out > peak_q_out[n]:
                peak_q_out[n] = q_out

    node_results = {}
    for n in topo_order:
        d_cm = round(peak_depth_cm[n], 2)
        node_results[n] = {
            "node_id": n,
            "name": G.nodes[n]["name"],
            "peak_depth_cm": d_cm,
            "risk_level": classify_risk(d_cm),
            "is_inundated": d_cm >= 25.0,
            "peak_q_in_m3s": round(peak_q_in[n], 3),
            "peak_q_out_m3s": round(peak_q_out[n], 3),
        }

    edge_results = {}
    for _, _, edata in G.edges(data=True):
        eid = edata["edge_id"]
        b = edge_blockages.get(eid, edata.get("blockage_factor", 0.0))
        eff_cap = max(edata["max_flow_capacity_m3s"] * (1.0 - b), 1e-6)
        utilization = min(1.0, peak_edge_flow[eid] / eff_cap)
        edge_results[eid] = {
            "edge_id": eid,
            "from_node_id": edata["from_node_id"],
            "to_node_id": edata["to_node_id"],
            "blockage_factor": round(b, 2),
            "peak_flow_m3s": round(peak_edge_flow[eid], 3),
            "utilization_pct": round(utilization * 100.0, 1),
        }

    inundated_count = sum(1 for r in node_results.values() if r["is_inundated"])
    return {
        "rainfall_mm_hr": rainfall_mm_hr,
        "duration_min": duration_min,
        "inundated_nodes_count": inundated_count,
        "nodes": node_results,
        "edges": edge_results,
    }


if __name__ == "__main__":
    graph = load_drainage_graph(Path(__file__).resolve().parent.parent / "data")

    # Test 1: Moderate-heavy rain (45 mm/hr) with clear drains
    clean = simulate_storm(graph, rainfall_mm_hr=45.0, duration_min=60)
    print(f"[Clean Drains @ 45 mm/hr] Inundated nodes (>=25 cm): {clean['inundated_nodes_count']}/30")
    print("  Vijayanagar Bus Stand (VEL_N09):", clean["nodes"]["VEL_N09"])

    # Test 2: Same storm with 85% blockage on VEL_E14 (VEL_N09 -> VEL_N14)
    blocked = simulate_storm(
        graph,
        rainfall_mm_hr=45.0,
        duration_min=60,
        edge_blockages={"VEL_E14": 0.85},
    )
    print(f"\n[85% Blockage on VEL_E14 @ 45 mm/hr] Inundated nodes (>=25 cm): {blocked['inundated_nodes_count']}/30")
    print("  Vijayanagar Bus Stand (VEL_N09):", blocked["nodes"]["VEL_N09"])