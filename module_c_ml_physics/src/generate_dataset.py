from pathlib import Path
import random
import networkx as nx
import pandas as pd
from physics_engine import load_drainage_graph, simulate_storm

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def compute_node_static_features(G: nx.DiGraph) -> dict:
    """Precompute upstream catchment metrics, feeding conduits, and nominal capacity."""
    static = {}
    for n in G.nodes():
        ancestors = nx.ancestors(G, n)
        upstream_nodes = ancestors | {n}
        upstream_area = sum(G.nodes[a]["catchment_area_m2"] for a in ancestors)

        # Effective impervious area (C * A) for node + all upstream ancestors
        local_weighted_area = G.nodes[n]["runoff_coeff_c"] * G.nodes[n]["catchment_area_m2"]
        upstream_weighted_area = sum(
            G.nodes[a]["runoff_coeff_c"] * G.nodes[a]["catchment_area_m2"] for a in ancestors
        )

        # All conduits feeding into this node's upstream catchment (multi-hop)
        upstream_edge_ids = [
            d["edge_id"]
            for u, v, d in G.edges(data=True)
            if u in ancestors and v in upstream_nodes
        ]

        out_edges = list(G.out_edges(n, data=True))
        nom_out_cap = sum(d["max_flow_capacity_m3s"] for _, _, d in out_edges)

        static[n] = {
            "elevation_m": G.nodes[n]["elevation_m"],
            "catchment_area_m2": G.nodes[n]["catchment_area_m2"],
            "runoff_coeff_c": G.nodes[n]["runoff_coeff_c"],
            "surface_storage_area_m2": G.nodes[n]["surface_storage_area_m2"],
            "is_outfall": int(G.nodes[n]["is_outfall"]),
            "upstream_area_m2": upstream_area,
            "total_weighted_area_m2": local_weighted_area + upstream_weighted_area,
            "nominal_out_cap_m3s": nom_out_cap,
            "upstream_edge_ids": upstream_edge_ids,
        }
    return static


def extract_feature_rows(
    G: nx.DiGraph,
    static_feats: dict,
    rainfall_mm_hr: float,
    duration_min: int,
    edge_blockages: dict,
    sim_result: dict | None = None,
) -> list[dict]:
    """Build one ML feature row per node for a given storm + blockage state."""
    rain_m_s = max(0.0, rainfall_mm_hr) / 3_600_000.0
    duration_sec = duration_min * 60.0
    edge_blockages = {
        eid: min(max(float(val), 0.0), 0.99)
        for eid, val in (edge_blockages or {}).items()
    }

    rows = []
    for n in G.nodes():
        sf = static_feats[n]
        out_edges = list(G.out_edges(n, data=True))
        in_edges = list(G.in_edges(n, data=True))

        if out_edges:
            eff_out_cap = sum(
                d["max_flow_capacity_m3s"] * (1.0 - edge_blockages.get(d["edge_id"], 0.0))
                for _, _, d in out_edges
            )
            max_out_blockage = max(
                edge_blockages.get(d["edge_id"], 0.0) for _, _, d in out_edges
            )
        else:
            eff_out_cap = 15.0
            max_out_blockage = 0.0

        if in_edges:
            avg_in_blockage = sum(
                edge_blockages.get(d["edge_id"], 0.0) for _, _, d in in_edges
            ) / len(in_edges)
            eff_in_cap = sum(
                d["max_flow_capacity_m3s"] * (1.0 - edge_blockages.get(d["edge_id"], 0.0))
                for _, _, d in in_edges
            )
        else:
            avg_in_blockage = 0.0
            eff_in_cap = 0.0

        # Multi-hop upstream blockage visibility
        up_eids = sf["upstream_edge_ids"]
        if up_eids:
            up_blocks = [edge_blockages.get(eid, 0.0) for eid in up_eids]
            upstream_max_blockage = max(up_blocks)
            upstream_avg_blockage = sum(up_blocks) / len(up_blocks)
        else:
            upstream_max_blockage = 0.0
            upstream_avg_blockage = 0.0

        # Physics-proxy input features (computed purely from inputs, zero leakage)
        est_gross_inflow = sf["total_weighted_area_m2"] * rain_m_s
        est_demand_cap_ratio = est_gross_inflow / max(eff_out_cap, 1e-3)
        est_excess_vol = max(0.0, (est_gross_inflow - eff_out_cap) * duration_sec)
        est_excess_depth_cm = (est_excess_vol / sf["surface_storage_area_m2"]) * 100.0

        row = {
            "node_id": n,
            "rainfall_mm_hr": round(rainfall_mm_hr, 2),
            "duration_min": duration_min,
            "elevation_m": sf["elevation_m"],
            "catchment_area_m2": sf["catchment_area_m2"],
            "runoff_coeff_c": sf["runoff_coeff_c"],
            "surface_storage_area_m2": sf["surface_storage_area_m2"],
            "is_outfall": sf["is_outfall"],
            "upstream_area_m2": sf["upstream_area_m2"],
            "nominal_out_cap_m3s": round(sf["nominal_out_cap_m3s"], 4),
            "effective_out_cap_m3s": round(eff_out_cap, 4),
            "eff_in_cap_m3s": round(eff_in_cap, 4),
            "max_out_blockage": round(max_out_blockage, 3),
            "avg_in_blockage": round(avg_in_blockage, 3),
            "upstream_max_blockage": round(upstream_max_blockage, 3),
            "upstream_avg_blockage": round(upstream_avg_blockage, 3),
            "est_gross_inflow_m3s": round(est_gross_inflow, 4),
            "est_demand_cap_ratio": round(est_demand_cap_ratio, 4),
            "est_excess_depth_cm": round(est_excess_depth_cm, 2),
        }
        if sim_result is not None:
            nres = sim_result["nodes"][n]
            row["peak_depth_cm"] = nres["peak_depth_cm"]
            row["is_inundated"] = int(nres["is_inundated"])
        rows.append(row)
    return rows


def generate_synthetic_dataset(
    data_dir: Path = DATA_DIR,
    n_scenarios: int = 1500,
    seed: int = 42,
) -> Path:
    rng = random.Random(seed)
    G = load_drainage_graph(data_dir)
    static_feats = compute_node_static_features(G)
    all_edge_ids = [d["edge_id"] for _, _, d in G.edges(data=True)]

    all_rows = []
    for _ in range(n_scenarios):
        rainfall = rng.uniform(10.0, 140.0)
        duration = rng.choice([30, 45, 60, 90, 120])

        num_blocked = rng.randint(0, 8)
        blocked_edges = rng.sample(all_edge_ids, k=num_blocked)
        blockages = {eid: round(rng.uniform(0.25, 0.95), 2) for eid in blocked_edges}

        sim = simulate_storm(G, rainfall_mm_hr=rainfall, duration_min=duration, edge_blockages=blockages)
        all_rows.extend(extract_feature_rows(G, static_feats, rainfall, duration, blockages, sim))

    df = pd.DataFrame(all_rows)
    out_csv = data_dir / "synthetic_storms.csv"
    df.to_csv(out_csv, index=False)
    print(f"[OK] Generated {len(df):,} rows across {n_scenarios} scenarios -> {out_csv}")
    print(f"     Inundated class balance (>=25 cm): {df['is_inundated'].mean() * 100:.1f}%")
    return out_csv


if __name__ == "__main__":
    generate_synthetic_dataset()