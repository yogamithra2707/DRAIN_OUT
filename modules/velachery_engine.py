import sys
from pathlib import Path
from typing import Dict, List, Optional

import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
MODULE_C_SRC = ROOT_DIR / "module_c_ml_physics" / "src"
MODULE_C_DATA = ROOT_DIR / "module_c_ml_physics" / "data"
MODULE_C_MODELS = ROOT_DIR / "module_c_ml_physics" / "models"

if str(MODULE_C_SRC) not in sys.path:
    sys.path.insert(0, str(MODULE_C_SRC))

from physics_engine import load_drainage_graph, simulate_storm  # noqa: E402
from predict import DrainOutPredictor  # noqa: E402
from what_if import run_what_if_simulation  # noqa: E402


@st.cache_resource
def get_velachery_predictor() -> DrainOutPredictor:
    """Load the Velachery XGBoost models once across Streamlit reruns."""
    return DrainOutPredictor(data_dir=MODULE_C_DATA, models_dir=MODULE_C_MODELS)


def get_velachery_nodes_and_edges() -> Dict:
    """Return node and edge metadata from the 30-node Velachery GeoJSON graph."""
    G = load_drainage_graph(MODULE_C_DATA)
    nodes = [
        {
            "node_id": nid,
            "name": data.get("name", nid),
            "lat": data["lat"],
            "lon": data["lon"],
            "elevation_m": data.get("elevation_m"),
            "is_outfall": data.get("is_outfall", False),
            "data_source": data.get("data_source", "swd_gis"),
        }
        for nid, data in G.nodes(data=True)
    ]
    edges = [
        {
            "edge_id": data["edge_id"],
            "from_node": u,
            "to_node": v,
            "diameter_m": data["diameter_m"],
            "max_flow_capacity_m3s": data["max_flow_capacity_m3s"],
            "coords": data.get("coords", []),
        }
        for u, v, data in G.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}


def run_velachery_analysis(
    rainfall_mm_hr: float = 55.0,
    duration_min: int = 60,
    edge_blockages: Optional[Dict[str, float]] = None,
    cleared_edge_ids: Optional[List[str]] = None,
    explain_node_id: str = "VEL_N09",
) -> Dict:
    """Run physics simulation, XGBoost nowcast, TreeSHAP explanation, and What-If intervention."""
    blockages = edge_blockages or {}
    G = load_drainage_graph(MODULE_C_DATA)
    physics_res = simulate_storm(
        G,
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        edge_blockages=blockages,
    )
    predictor = get_velachery_predictor()
    ml_res = predictor.predict_network(
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        edge_blockages=blockages,
    )
    shap_res = predictor.explain_node(
        node_id=explain_node_id,
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        edge_blockages=blockages,
    )
    what_if_res = run_what_if_simulation(
        rainfall_mm_hr=rainfall_mm_hr,
        duration_min=duration_min,
        active_blockages=blockages,
        cleared_edge_ids=cleared_edge_ids or [],
        data_dir=MODULE_C_DATA,
    )
    return {
        "physics": physics_res,
        "ml": ml_res,
        "shap": shap_res,
        "what_if": what_if_res,
    }


def build_shap_waterfall_figure(explanation: Dict) -> go.Figure:
    """Interactive dark-mode Plotly waterfall chart explaining why a node is at risk."""
    groups = list(explanation["grouped_contributions_cm"].keys())
    vals = list(explanation["grouped_contributions_cm"].values())

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["absolute"] + ["relative"] * len(groups) + ["total"],
            x=["Baseline Avg"] + groups + ["Predicted Depth"],
            y=[explanation["base_depth_cm"]] + vals + [explanation["predicted_depth_cm"]],
            text=[f"{explanation['base_depth_cm']:.1f} cm"]
            + [f"{v:+.1f} cm" for v in vals]
            + [f"{explanation['predicted_depth_cm']:.1f} cm"],
            textposition="outside",
            increasing={"marker": {"color": "#ef4444"}},
            decreasing={"marker": {"color": "#22c55e"}},
            totals={"marker": {"color": "#38bdf8"}},
        )
    )
    fig.update_layout(
        title=f"Why is {explanation['name']} ({explanation['node_id']}) at {explanation['risk_level']} Risk?",
        yaxis_title="Flood Depth Contribution (cm)",
        template="plotly_dark",
        height=390,
        margin=dict(t=55, b=35, l=45, r=25),
    )
    return fig


def build_shap_top_features_figure(explanation: Dict, top_n: int = 8) -> go.Figure:
    """Horizontal Plotly bar chart of the top individual XGBoost TreeSHAP drivers."""
    items = list(explanation["feature_shap_cm"].items())[:top_n][::-1]
    labels = [k for k, _ in items]
    values = [v for _, v in items]
    colors = ["#ef4444" if v >= 0 else "#22c55e" for v in values]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=colors,
            text=[f"{v:+.2f} cm" for v in values],
            textposition="outside",
        )
    )
    fig.update_layout(
        title=f"Top {top_n} Individual Feature Contributions ({explanation['node_id']})",
        xaxis_title="SHAP Impact on Predicted Depth (cm)",
        template="plotly_dark",
        height=360,
        margin=dict(t=50, b=35, l=170, r=45),
    )
    return fig


if __name__ == "__main__":
    out = run_velachery_analysis(
        rainfall_mm_hr=65.0,
        duration_min=60,
        edge_blockages={"VEL_E14": 0.85},
        cleared_edge_ids=["VEL_E14"],
        explain_node_id="VEL_N09",
    )
    print("SHAP Explanation for VEL_N09:", out["shap"])