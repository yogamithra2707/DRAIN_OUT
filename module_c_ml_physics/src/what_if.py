from pathlib import Path
from typing import Dict, List, Optional
from physics_engine import load_drainage_graph, simulate_storm

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def run_what_if_simulation(
    rainfall_mm_hr: float,
    duration_min: int = 60,
    active_blockages: Optional[Dict[str, float]] = None,
    cleared_edge_ids: Optional[List[str]] = None,
    capacity_multiplier: float = 1.0,
    data_dir: Path = DATA_DIR,
) -> Dict:
    """
    Compare baseline flood conditions vs. an operator intervention
    (clearing blocked edges and/or scaling conduit capacity).
    """
    G = load_drainage_graph(data_dir)
    baseline_blockages = dict(active_blockages or {})

    # 1. Baseline simulation with current blockages
    baseline = simulate_storm(
        G,
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        edge_blockages=baseline_blockages,
    )

    # 2. Apply intervention (clear specified edges & scale capacity if requested)
    G_after = G.copy()
    if capacity_multiplier != 1.0:
        for _, _, edata in G_after.edges(data=True):
            edata["max_flow_capacity_m3s"] *= max(0.1, capacity_multiplier)

    after_blockages = dict(baseline_blockages)
    for eid in cleared_edge_ids or []:
        after_blockages[eid] = 0.0

    simulated = simulate_storm(
        G_after,
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        edge_blockages=after_blockages,
    )

    # 3. Compute node-by-node deltas and newly passable roads (< 25 cm)
    node_impacts = []
    newly_passable_nodes = []
    for nid, b_node in baseline["nodes"].items():
        s_node = simulated["nodes"][nid]
        delta_cm = round(s_node["peak_depth_cm"] - b_node["peak_depth_cm"], 2)
        if b_node["is_inundated"] and not s_node["is_inundated"]:
            newly_passable_nodes.append(nid)
        node_impacts.append({
            "node_id": nid,
            "name": b_node["name"],
            "baseline_depth_cm": b_node["peak_depth_cm"],
            "simulated_depth_cm": s_node["peak_depth_cm"],
            "delta_depth_cm": delta_cm,
            "baseline_risk": b_node["risk_level"],
            "simulated_risk": s_node["risk_level"],
        })

    return {
        "intervention": {
            "cleared_edge_ids": cleared_edge_ids or [],
            "capacity_multiplier": capacity_multiplier,
        },
        "summary": {
            "baseline_inundated_count": baseline["inundated_nodes_count"],
            "simulated_inundated_count": simulated["inundated_nodes_count"],
            "newly_passable_nodes": newly_passable_nodes,
        },
        "nodes": node_impacts,
    }


if __name__ == "__main__":
    result = run_what_if_simulation(
        rainfall_mm_hr=55.0,
        duration_min=60,
        active_blockages={"VEL_E14": 0.85, "VEL_E20": 0.85},
        cleared_edge_ids=["VEL_E14"],
    )
    print("[OK] What-If Summary:", result["summary"])
    for n in result["nodes"]:
        if n["delta_depth_cm"] != 0.0 or n["baseline_depth_cm"] >= 25.0:
            print(
                f"     {n['node_id']} ({n['name']}): "
                f"{n['baseline_depth_cm']} cm [{n['baseline_risk']}] -> "
                f"{n['simulated_depth_cm']} cm [{n['simulated_risk']}] "
                f"(delta: {n['delta_depth_cm']:+.2f} cm)"
            )