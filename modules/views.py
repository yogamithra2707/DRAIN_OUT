"""Modular Streamlit views for all 8 DRAIN OUT municipal dashboard pages."""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from streamlit_folium import st_folium

from modules.velachery_engine import (
    get_velachery_nodes_and_edges,
    run_velachery_analysis,
    build_shap_waterfall_figure,
    build_shap_top_features_figure,
)
from modules.config import ZONES, RISK_COLORS
from modules.data_simulator import (
    generate_monitoring_data,
    generate_sensor_stream,
    load_sample_data,
)
from modules.flood_prediction import (
    calculate_risk,
    explain_risk_components,
    predict_flood_horizon,
)
from modules.drainage_network import (
    build_drainage_network,
    find_bottlenecks,
    build_municipal_drainage_network,
    analyze_municipal_network,
    get_downstream_impact,
    plot_drainage_topology,
)
from modules.gis_map import build_gis_risk_map
from modules.what_if_simulator import run_what_if_scenario
from modules.alert_system import create_alert, evaluate_zone_alerts
from modules.ui_components import (
    render_page_header,
    render_simulated_notice,
    apply_dark_plotly_theme,
)
from modules.catchment_model import STORM_SCENARIOS, simulate_catchment_timeline
from modules.grid_command_ui import render_command_centre_html
from modules.report_generator import generate_advisory_docx


@st.cache_data(show_spinner=False)
def _cached_catchment_sim(
    scenario_name: str,
    blocked_tuple: tuple,
    blockage_pct: int,
) -> dict:
    blockages = {eid: blockage_pct / 100.0 for eid in blocked_tuple}
    return simulate_catchment_timeline(scenario_name, edge_blockages=blockages)


def render_catchment_grid_model() -> None:
    """Velachery 30-node physics + XGBoost engine projected onto the 10x10 command-centre grid."""
    edge_meta = get_velachery_nodes_and_edges()["edges"]
    edge_labels = {
        f"{e['edge_id']} ({e['from_node']} → {e['to_node']}, Ø{e['diameter_m']}m)": e["edge_id"]
        for e in edge_meta
    }

    c1, c2, c3, c4 = st.columns([1.4, 1.3, 0.75, 1.0])
    with c1:
        scenario_name = st.selectbox(
            "Velachery Storm Scenario",
            list(STORM_SCENARIOS.keys()),
            index=0,
        )
    with c2:
        sel_labels = st.multiselect(
            "Blocked Conduits (e.g. VEL_E14)",
            list(edge_labels.keys()),
            default=[],
        )
        blocked_tuple = tuple(sorted(edge_labels[lbl] for lbl in sel_labels))
    with c3:
        blockage_pct = st.slider(
            "Block %",
            10,
            95,
            85,
            step=5,
            disabled=not sel_labels,
        )

    sim_data = _cached_catchment_sim(scenario_name, blocked_tuple, blockage_pct)

    with c4:
        report_min = st.selectbox(
            "Report Time",
            [f"+{t} min" for t in sim_data["times_min"][::6]],
            index=2,
            help="Selects the timestamp exported inside the downloadable Word (.docx) advisory report.",
        )
        rep_t = int(report_min.replace("+", "").replace(" min", ""))
        rep_idx = sim_data["times_min"].index(rep_t)

    btn_col, note_col = st.columns([1.1, 3.0])
    with btn_col:
        try:
            docx_bytes = generate_advisory_docx(
                sim_data,
                frame_idx=rep_idx,
                origin="Phoenix Marketcity",
                destination="Kaiveli Junction",
                vehicle="Car",
            )
            safe_slug = scenario_name.lower().replace(" ", "_").replace("(", "").replace(")", "")
            st.download_button(
                "📄 Download Velachery Report (.docx)",
                data=docx_bytes,
                file_name=f"DRAIN_OUT_Velachery_{safe_slug}_t{rep_t}m.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width="stretch",
            )
        except Exception as exc:
            st.error(f"Report generation failed: {exc}")
    with note_col:
        st.caption(
            "Simulated storm forcing (no live field sensors) • 30-node Velachery Rational/Manning physics "
            "+ batched XGBoost depth surrogate projected via IDW. Click canvas cells for quick local routing "
            "checks; use Blocked Conduits above for full downstream hydraulic propagation. (XGBoost predicts "
            "steady-storm depth, so it diverges from receding ponded water after rain tapers off.)"
        )

    render_command_centre_html(sim_data, height=1060)

def _render_kpi_strip(
    rainfall: float,
    water_level: float,
    drain_capacity: float,
    risk_score: float,
    risk_label: str,
    zone_cfg: dict,
) -> None:
    crit_cm = float(zone_cfg.get("critical_water_cm", 120.0))
    water_delta = round(water_level - crit_cm, 1)
    water_delta_str = f"{water_delta:+.0f} cm vs {crit_cm:.0f} cm crit"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rainfall Intensity (Sim)", f"{rainfall:.1f} mm/hr", "Heavy" if rainfall >= 65 else "Normal")
    c2.metric("Water Level (Sim)", f"{water_level:.1f} cm", water_delta_str, delta_color="inverse")
    c3.metric("Drain Capacity (Sim)", f"{drain_capacity:.0f}%", "Constrained" if drain_capacity < 50 else "Available")
    c4.metric("Flood Risk (Heuristic)", risk_label, f"{risk_score:.1f} / 100")


def render_overview(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
    zones_df: pd.DataFrame,
    tick: int,
) -> None:
    """Overview command-centre view combining KPIs, trends, GIS preview, and alerts."""
    score, label = calculate_risk(rainfall, water_level, drain_capacity)
    zone_cfg = ZONES[zone]

    render_page_header(
        "Municipal Flood Command Overview",
        "Coupled rainfall, water-level, drainage capacity, and risk summary across illustrative Chennai zones.",
        label,
        score,
        zone,
    )
    render_simulated_notice()
    _render_kpi_strip(rainfall, water_level, drain_capacity, score, label, zone_cfg)

    st.markdown("---")
    history = generate_monitoring_data(rainfall, water_level, points=24, seed=42 + tick)

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Simulated Rainfall & Water-Level Trajectory")
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Bar(
                x=history["time"],
                y=history["rainfall_mm_hr"],
                name="Rainfall (mm/hr)",
                marker_color="rgba(56, 189, 248, 0.55)",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=history["time"],
                y=history["water_level_cm"],
                name="Water Level (cm)",
                mode="lines+markers",
                line=dict(color="#f59e0b", width=2.5),
            ),
            secondary_y=True,
        )
        apply_dark_plotly_theme(fig, height=340)
        fig.update_yaxes(title_text="Rainfall (mm/hr)", secondary_y=False)
        fig.update_yaxes(title_text="Water Level (cm)", secondary_y=True)
        st.plotly_chart(fig, width="stretch")

    with col_right:
        st.subheader("Multi-Zone Heuristic Risk Snapshot (Simulated)")
        fig_bar = px.bar(
            zones_df.sort_values("Risk Score", ascending=True),
            x="Risk Score",
            y="Short Name",
            orientation="h",
            color="Risk Level",
            color_discrete_map=RISK_COLORS,
            text="Risk Score",
            hover_data=["Basin", "Rainfall (mm/hr)", "Water Level (cm)", "Drain Capacity (%)"],
        )
        fig_bar.update_traces(textposition="outside")
        apply_dark_plotly_theme(fig_bar, height=340)
        fig_bar.update_xaxes(range=[0, 112], title_text="Heuristic Risk Score (/100)")
        fig_bar.update_yaxes(title_text="")
        st.plotly_chart(fig_bar, width="stretch")

    st.markdown("---")
    map_col, status_col = st.columns([1.35, 1.0])
    muni_graph = build_municipal_drainage_network(rainfall, drain_capacity)
    net_info = analyze_municipal_network(muni_graph)

    with map_col:
        st.subheader("GIS Basin Preview (Illustrative Locations)")
        try:
            gis_map = build_gis_risk_map(
                zones_df,
                muni_graph,
                center_lat=zone_cfg["lat"],
                center_lon=zone_cfg["lon"],
                zoom_start=11,
                tile_style="Dark Navy (CartoDB)",
            )
            st_folium(gis_map, use_container_width=True, height=340, returned_objects=[])
        except Exception as exc:
            st.error(f"Could not render GIS preview map: {exc}")

    with status_col:
        st.subheader("Active Zone Advisory & Network Status")
        alert_msg = create_alert(label, score, zone)
        if label == "Critical":
            st.error(alert_msg)
        elif label == "High":
            st.warning(alert_msg)
        elif label == "Moderate":
            st.info(alert_msg)
        else:
            st.success(alert_msg)

        n1, n2 = st.columns(2)
        n1.metric("Drain Segments", net_info["edge_count"])
        n2.metric("Bottlenecks (>=85%)", net_info["bottleneck_count"])

        if net_info["ok"] and not net_info["bottlenecks_df"].empty:
            st.dataframe(
                net_info["bottlenecks_df"][["From", "To", "Utilization (%)", "Status"]].head(4),
                width="stretch",
                hide_index=True,
            )
        else:
            st.success("No drainage bottlenecks (>=85% utilization) under current simulated load.")


def render_live_monitoring(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
    zones_df: pd.DataFrame,
) -> None:
    """Simulated IoT sensor telemetry feed and historical sample CSV viewer."""
    score, label = calculate_risk(rainfall, water_level, drain_capacity)
    zone_cfg = ZONES[zone]

    render_page_header(
        "Live Monitoring (Simulated IoT Feed)",
        f"Streaming telemetry simulation for {zone} ({zone_cfg['sensor_id']} • {zone_cfg['basin']}).",
        label,
        score,
        zone,
    )
    render_simulated_notice(compact=True)

    ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.4, 2.0])
    with ctrl1:
        if st.button("🔄 Simulate Next Telemetry Tick", width="stretch"):
            st.session_state["sim_tick"] = st.session_state.get("sim_tick", 0) + 1
            st.rerun()
    with ctrl2:
        window_choice = st.selectbox("Telemetry Window", ["Last 1 hour (12 pts)", "Last 2 hours (24 pts)", "Last 3 hours (36 pts)"], index=1)
        pts_map = {"Last 1 hour (12 pts)": 12, "Last 2 hours (24 pts)": 24, "Last 3 hours (36 pts)": 36}
        points = pts_map[window_choice]
    with ctrl3:
        st.caption(
            f"Simulated Tick #{st.session_state.get('sim_tick', 0)} • "
            f"Sensor ID: `{zone_cfg['sensor_id']}` • Basin: `{zone_cfg['basin']}`"
        )

    tick = st.session_state.get("sim_tick", 0)
    stream_df = generate_sensor_stream(zone, rainfall, water_level, drain_capacity, points=points, tick=tick)
    latest = stream_df.iloc[-1]

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Rainfall (Sim)", f"{latest['rainfall_mm_hr']:.1f} mm/hr")
    m2.metric("Water Level (Sim)", f"{latest['water_level_cm']:.1f} cm")
    m3.metric("Drain Load (Sim)", f"{latest['drain_load_pct']:.1f}%")
    m4.metric("Surface Runoff (Sim)", f"{latest['runoff_m3_s']:.2f} m³/s")
    m5.metric("Soil Saturation (Sim)", f"{latest['soil_saturation_pct']:.1f}%")

    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Rainfall vs. Water Level Stream (Simulated)")
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Scatter(x=stream_df["time"], y=stream_df["rainfall_mm_hr"], name="Rainfall (mm/hr)", line=dict(color="#38bdf8", width=2.5)),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(x=stream_df["time"], y=stream_df["water_level_cm"], name="Water Level (cm)", line=dict(color="#f97316", width=2.5)),
            secondary_y=True,
        )
        fig.add_hline(
            y=zone_cfg["critical_water_cm"],
            line_dash="dash",
            line_color="#ef4444",
            annotation_text=f"Crit ({zone_cfg['critical_water_cm']} cm)",
            secondary_y=True,
        )
        apply_dark_plotly_theme(fig, height=340)
        st.plotly_chart(fig, width="stretch")

    with c_right:
        st.subheader("Drain Load, Saturation & Heuristic Risk (Simulated)")
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=stream_df["time"], y=stream_df["drain_load_pct"],
            name="Drain Load (%)", fill="tozeroy", line=dict(color="#60a5fa", width=2),
        ))
        fig2.add_trace(go.Scatter(
            x=stream_df["time"], y=stream_df["soil_saturation_pct"],
            name="Soil Saturation (%)", line=dict(color="#a78bfa", width=2, dash="dot"),
        ))
        fig2.add_trace(go.Scatter(
            x=stream_df["time"], y=stream_df["risk_score"],
            name="Heuristic Risk (/100)", line=dict(color="#ef4444", width=2.2),
        ))
        apply_dark_plotly_theme(fig2, height=340)
        fig2.update_yaxes(range=[0, 105])
        st.plotly_chart(fig2, width="stretch")

    st.markdown("---")
    tab1, tab2 = st.tabs(["All Simulated Zone Sensors", "Sample CSV Reference (data/sample_data.csv)"])
    with tab1:
        display_cols = [
            "Sensor ID", "Zone", "Basin", "Rainfall (mm/hr)", "Water Level (cm)",
            "Critical Threshold (cm)", "Drain Capacity (%)", "Risk Score", "Risk Level", "Telemetry Status",
        ]
        st.dataframe(zones_df[display_cols], width="stretch", hide_index=True)
        csv_bytes = stream_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Simulated Zone Telemetry (CSV)",
            data=csv_bytes,
            file_name=f"drain_out_simulated_{zone_cfg['sensor_id']}.csv",
            mime="text/csv",
        )
    with tab2:
        sample_res = load_sample_data()
        if sample_res["ok"]:
            st.caption("Static starter CSV snapshot from `data/sample_data.csv` (simulated baseline readings):")
            st.dataframe(sample_res["df"], width="stretch", hide_index=True)
        else:
            st.warning(sample_res["error"])


def render_flood_prediction(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
) -> None:
    """Transparent heuristic breakdown + Scikit-learn prototype short-term nowcasting."""
    zone_cfg = ZONES[zone]
    breakdown = explain_risk_components(rainfall, water_level, drain_capacity)
    score = breakdown["score"]
    label = breakdown["label"]

    render_page_header(
        "Flood Prediction & Transparent Risk Engine",
        "Auditable heuristic scoring paired with a prototype Scikit-learn +15 to +120 min nowcast model.",
        label,
        score,
        zone,
    )
    render_simulated_notice(compact=True)

    st.subheader("1. Transparent Heuristic Risk Calculation (Auditable Formula)")
    st.info(breakdown["formula_summary"])

    h_left, h_right = st.columns([1.2, 1.0])
    with h_left:
        comp_df = breakdown["components_df"]
        st.dataframe(comp_df, width="stretch", hide_index=True)
        st.caption(
            "Risk Bands: **Low** (< 25) • **Moderate** (25 – 49.9) • **High** (50 – 74.9) • **Critical** (>= 75)"
        )
    with h_right:
        fig_comp = px.bar(
            comp_df,
            x="Contribution (pts)",
            y="Factor",
            orientation="h",
            text="Contribution (pts)",
            color="Factor",
            color_discrete_sequence=["#38bdf8", "#f59e0b", "#ef4444"],
        )
        fig_comp.update_traces(textposition="outside")
        apply_dark_plotly_theme(fig_comp, height=250)
        fig_comp.update_layout(showlegend=False)
        fig_comp.update_xaxes(range=[0, 48], title_text="Points Contributed (max 40 / 40 / 20)")
        fig_comp.update_yaxes(title_text="")
        st.plotly_chart(fig_comp, width="stretch")

    st.markdown("---")
    st.subheader("2. Prototype Scikit-learn Nowcast (+15 min to +2 hr)")
    p1, p2, p3 = st.columns(3)
    with p1:
        soil_sat = st.slider("Soil Saturation (%)", 20, 100, 68, help="Higher antecedent moisture increases surface runoff.")
    with p2:
        imperv = st.slider("Surface Imperviousness", 0.50, 0.95, float(zone_cfg.get("imperviousness", 0.82)), step=0.02)
    with p3:
        rain_trend = st.slider("Expected 2-Hr Rainfall Trend (%)", -40, 60, 10, help="Simulated storm intensification or easing over the next 2 hours.")

    forecast_res = predict_flood_horizon(
        rainfall_mm_hr=rainfall,
        water_level_cm=water_level,
        drain_capacity_percent=drain_capacity,
        soil_saturation_pct=soil_sat,
        imperviousness=imperv,
        rainfall_trend_pct=rain_trend,
    )

    if not forecast_res["ok"]:
        st.error(forecast_res["error"])
        return

    metrics = forecast_res["model_metrics"]
    fc_df = forecast_res["forecast_df"]
    st.warning(forecast_res["model_note"])

    mk1, mk2, mk3, mk4 = st.columns(4)
    mk1.metric("Prototype Test R²", f"{metrics['r2_score']:.3f}")
    mk2.metric("Prototype Test MAE", f"±{metrics['mae_cm']:.2f} cm")
    mk3.metric("Peak +2h Water (Est.)", f"{fc_df['Predicted Water Level (cm)'].max():.1f} cm")
    mk4.metric("Peak +2h Risk (Est.)", f"{fc_df['Predicted Risk Score'].max():.1f}/100")

    f_left, f_right = st.columns([1.45, 1.0])
    with f_left:
        upper = fc_df["Predicted Water Level (cm)"] + fc_df["Confidence Band (±cm)"]
        lower = (fc_df["Predicted Water Level (cm)"] - fc_df["Confidence Band (±cm)"]).clip(lower=0.0)

        fig_fc = go.Figure()
        fig_fc.add_trace(go.Scatter(
            x=list(fc_df["Horizon"]) + list(fc_df["Horizon"][::-1]),
            y=list(upper) + list(lower[::-1]),
            fill="toself",
            fillcolor="rgba(56, 189, 248, 0.18)",
            line=dict(color="rgba(255,255,255,0)"),
            name="MAE Confidence Band",
        ))
        fig_fc.add_trace(go.Scatter(
            x=fc_df["Horizon"],
            y=fc_df["Predicted Water Level (cm)"],
            mode="lines+markers+text",
            text=[f"{v:.0f} cm" for v in fc_df["Predicted Water Level (cm)"]],
            textposition="top center",
            line=dict(color="#38bdf8", width=3),
            name="Predicted Water Level (cm)",
        ))
        fig_fc.add_hline(
            y=zone_cfg["critical_water_cm"],
            line_dash="dash",
            line_color="#ef4444",
            annotation_text=f"Zone Critical Threshold ({zone_cfg['critical_water_cm']} cm)",
        )
        apply_dark_plotly_theme(fig_fc, height=340, title="Short-Horizon Water-Level Nowcast (Prototype ML)")
        fig_fc.update_yaxes(title_text="Water Level (cm)")
        st.plotly_chart(fig_fc, width="stretch")

    with f_right:
        fig_imp = px.bar(
            forecast_res["importance_df"].sort_values("Importance", ascending=True),
            x="Importance",
            y="Feature",
            orientation="h",
            text="Importance",
            color_discrete_sequence=["#60a5fa"],
        )
        fig_imp.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        apply_dark_plotly_theme(fig_imp, height=340, title="RandomForest Feature Importance (%)")
        fig_imp.update_xaxes(range=[0, 65], title_text="Relative Importance (%)")
        fig_imp.update_yaxes(title_text="")
        st.plotly_chart(fig_imp, width="stretch")

    st.dataframe(fc_df, width="stretch", hide_index=True)
    _render_velachery_explainable_twin(rainfall)

def _render_velachery_explainable_twin(rainfall: float) -> None:
    """30-Node Velachery Physics + XGBoost + TreeSHAP Explainable AI Panel."""
    import folium

    st.markdown("---")
    st.subheader("3. Velachery 30-Node Digital Twin (Physics + XGBoost + TreeSHAP)")
    st.caption(
        "Real 30-junction, 39-conduit Velachery drainage DAG • Street thresholds: "
        "LOW (<10 cm), MEDIUM (10–25 cm), HIGH (≥25 cm vehicle-impassable) • "
        "Dashed markers = terrain_fallback nodes."
    )

    graph_meta = get_velachery_nodes_and_edges()
    nodes_list = graph_meta["nodes"]
    edges_list = graph_meta["edges"]

    node_label_map = {
        f"{n['node_id']} — {n['name']}"
        + (" [terrain_fallback]" if n.get("data_source") == "terrain_fallback" else ""): n["node_id"]
        for n in nodes_list
    }
    edge_label_map = {
        f"{e['edge_id']} ({e['from_node']} → {e['to_node']}, Ø{e['diameter_m']}m)": e["edge_id"]
        for e in edges_list
    }

    default_node_idx = next(
        (i for i, k in enumerate(node_label_map.keys()) if k.startswith("VEL_N09")), 0
    )
    default_edge_label = next(
        (k for k in edge_label_map.keys() if k.startswith("VEL_E14")),
        list(edge_label_map.keys())[0],
    )

    c1, c2, c3, c4 = st.columns([1.4, 1.4, 0.9, 1.1])
    with c1:
        selected_node_label = st.selectbox(
            "Inspect Velachery Junction (SHAP)",
            list(node_label_map.keys()),
            index=default_node_idx,
        )
        selected_node_id = node_label_map[selected_node_label]
    with c2:
        blocked_edge_labels = st.multiselect(
            "Simulate Blocked Conduits",
            list(edge_label_map.keys()),
            default=[default_edge_label],
        )
        blocked_ids = [edge_label_map[lbl] for lbl in blocked_edge_labels]
    with c3:
        blockage_pct = st.slider("Blockage (%)", 10, 95, 85, step=5)
    with c4:
        clear_intervention = st.checkbox(
            "What-If: Clear Blocked Pipes",
            value=False,
            help="Simulates emergency desilting/clearing of the selected blocked conduits.",
        )

    active_blockages = {eid: blockage_pct / 100.0 for eid in blocked_ids}
    baseline_analysis = run_velachery_analysis(
        rainfall_mm_hr=float(rainfall),
        duration_min=60,
        edge_blockages=active_blockages,
        cleared_edge_ids=None,
        explain_node_id=selected_node_id,
    )

    effective_blockages = {} if clear_intervention else active_blockages
    if clear_intervention:
        active_analysis = run_velachery_analysis(
            rainfall_mm_hr=float(rainfall),
            duration_min=60,
            edge_blockages={},
            cleared_edge_ids=None,
            explain_node_id=selected_node_id,
        )
    else:
        active_analysis = baseline_analysis

    shap_exp = active_analysis["shap"]
    phys_nodes = active_analysis["physics"].get("nodes", {})
    ml_nodes = {n["node_id"]: n for n in active_analysis["ml"].get("nodes", [])}

    high_count = sum(
        1 for v in phys_nodes.values() if float(v.get("peak_depth_cm", 0.0)) >= 25.0
    )
    med_count = sum(
        1 for v in phys_nodes.values() if 10.0 <= float(v.get("peak_depth_cm", 0.0)) < 25.0
    )
    baseline_depth = baseline_analysis["shap"]["predicted_depth_cm"]
    current_depth = shap_exp["predicted_depth_cm"]
    depth_delta = round(current_depth - baseline_depth, 2)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        f"{selected_node_id} XGBoost Depth",
        f"{current_depth:.1f} cm",
        f"{depth_delta:+.1f} cm after clearing" if clear_intervention else shap_exp["risk_level"],
        delta_color="inverse" if clear_intervention else "off",
    )
    k2.metric("SHAP Baseline Avg", f"{shap_exp['base_depth_cm']:.1f} cm")
    k3.metric("HIGH Risk Nodes (≥25 cm)", f"{high_count} / {len(nodes_list)}")
    k4.metric("MEDIUM Risk Nodes (10–25 cm)", f"{med_count} / {len(nodes_list)}")

    # Interactive TreeSHAP Plotly Charts
    ch_left, ch_right = st.columns(2)
    with ch_left:
        st.plotly_chart(build_shap_waterfall_figure(shap_exp), width="stretch")
    with ch_right:
        st.plotly_chart(build_shap_top_features_figure(shap_exp, top_n=8), width="stretch")

    # 30-Node Velachery GIS Map + Node Table
    map_col, tbl_col = st.columns([1.25, 1.0])
    with map_col:
        st.markdown("**Velachery 30-Node Micro-Drainage Map**")
        vmap = folium.Map(location=[12.9795, 80.2210], zoom_start=14, tiles="CartoDB dark_matter")
        node_coords = {n["node_id"]: (n["lat"], n["lon"]) for n in nodes_list}

        for edge in edges_list:
            u, v = edge["from_node"], edge["to_node"]
            if u in node_coords and v in node_coords:
                is_blk = edge["edge_id"] in effective_blockages
                folium.PolyLine(
                    locations=[node_coords[u], node_coords[v]],
                    color="#ef4444" if is_blk else "#38bdf8",
                    weight=4 if is_blk else 2,
                    opacity=0.9 if is_blk else 0.55,
                    tooltip=f"{edge['edge_id']}: {u} → {v}" + (" [BLOCKED]" if is_blk else ""),
                ).add_to(vmap)

        table_rows = []
        for n in nodes_list:
            nid = n["node_id"]
            pinfo = phys_nodes.get(nid, {})
            minfo = ml_nodes.get(nid, {})
            depth = float(pinfo.get("peak_depth_cm", 0.0))
            xgb_depth = float(minfo.get("predicted_depth_cm", depth))
            rlevel = "HIGH" if depth >= 25.0 else "MEDIUM" if depth >= 10.0 else "LOW"
            color = "#ef4444" if rlevel == "HIGH" else "#f59e0b" if rlevel == "MEDIUM" else "#22c55e"
            is_fallback = n.get("data_source") == "terrain_fallback"

            marker_kwargs = dict(
                location=[n["lat"], n["lon"]],
                radius=8 if nid == selected_node_id else 6,
                color="#ffffff" if nid == selected_node_id else ("#cbd5e1" if is_fallback else color),
                weight=2.5 if (nid == selected_node_id or is_fallback) else 2,
                fill=True,
                fill_color=color,
                fill_opacity=0.88,
                tooltip=(
                    f"{nid} ({n['name']}): Physics {depth:.1f} cm | XGBoost {xgb_depth:.1f} cm [{rlevel}]"
                    + (" • terrain_fallback" if is_fallback else "")
                ),
            )
            if is_fallback:
                marker_kwargs["dash_array"] = "4, 4"

            folium.CircleMarker(**marker_kwargs).add_to(vmap)

            table_rows.append({
                "Node": nid,
                "Junction": n["name"],
                "Physics (cm)": round(depth, 1),
                "XGBoost (cm)": round(xgb_depth, 1),
                "Risk": rlevel,
                "Source": n.get("data_source", "drain_map"),
            })

        st_folium(vmap, use_container_width=True, height=360, returned_objects=[])

    with tbl_col:
        st.markdown("**Top Inundated Velachery Junctions**")
        vel_df = pd.DataFrame(table_rows).sort_values("Physics (cm)", ascending=False)
        st.dataframe(vel_df, width="stretch", height=360, hide_index=True)

def render_drainage_network(
    zone: str,
    rainfall: float,
    drain_capacity: float,
    water_level: float,
) -> None:
    """NetworkX stormwater drainage topology, bottleneck detection, and cascade tracing."""
    score, label = calculate_risk(rainfall, water_level, drain_capacity)
    render_page_header(
        "Drainage Network & Bottleneck Analysis",
        "NetworkX directed-graph flow propagation, culvert bottleneck detection, and outfall path tracing.",
        label,
        score,
        zone,
    )
    render_simulated_notice(compact=True)

    base_graph = build_municipal_drainage_network(rainfall, drain_capacity)
    all_seg_ids = [d["segment_id"] for _, _, d in base_graph.edges(data=True)]

    ctrl1, ctrl2, ctrl3 = st.columns([1.6, 1.0, 1.0])
    with ctrl1:
        blocked = st.multiselect("Simulate Debris / Culvert Blockages (65% capacity loss)", all_seg_ids, default=[])
    with ctrl2:
        desilt_boost = st.slider("Desilting Capacity Gain (%)", 0, 35, 0)
    with ctrl3:
        pump_boost = st.slider("Pumping Station Boost (%)", 0, 50, 0)

    graph = build_municipal_drainage_network(
        rainfall_mm_hr=rainfall,
        drain_capacity_percent=drain_capacity,
        blocked_edges=blocked,
        desilting_boost_pct=desilt_boost,
        pump_boost_pct=pump_boost,
    )
    net_res = analyze_municipal_network(graph)
    if not net_res["ok"]:
        st.error(net_res["error"])
        return

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Network Nodes", net_res["node_count"])
    k2.metric("Drain Segments", net_res["edge_count"])
    k3.metric("Bottlenecks (>=85%)", net_res["bottleneck_count"])
    k4.metric("Peak Segment Util.", f"{net_res['max_utilization']:.1f}%")

    st.subheader("Interactive Drainage Topology (Simulated Flows)")
    topo_fig = plot_drainage_topology(graph)
    st.plotly_chart(topo_fig, width="stretch")

    c_left, c_right = st.columns([1.2, 1.0])
    with c_left:
        st.subheader("Segment Utilization Profile")
        seg_df = net_res["segments_df"]
        fig_util = px.bar(
            seg_df.sort_values("Utilization (%)", ascending=True),
            x="Utilization (%)",
            y="Segment ID",
            orientation="h",
            color="Status",
            color_discrete_map={
                "Normal": "#38bdf8",
                "Elevated Load": "#f59e0b",
                "Potential Bottleneck": "#f97316",
                "Surcharged (Critical)": "#ef4444",
            },
            text="Utilization (%)",
        )
        fig_util.add_vline(x=85, line_dash="dash", line_color="#ef4444", annotation_text="85% Bottleneck Threshold")
        apply_dark_plotly_theme(fig_util, height=360)
        fig_util.update_yaxes(title_text="")
        st.plotly_chart(fig_util, width="stretch")

    with c_right:
        st.subheader("Downstream Cascade & Outfall Tracer")
        node_options = {f"{d['label']} ({nid})": nid for nid, d in graph.nodes(data=True)}
        selected_label = st.selectbox("Inspect Node Downstream Impact", list(node_options.keys()), index=1)
        selected_nid = node_options[selected_label]
        impact = get_downstream_impact(graph, selected_nid)

        if impact["downstream_labels"]:
            st.markdown("**Downstream Nodes Affected:** " + " → ".join(impact["downstream_labels"]))
        else:
            st.info("Terminal outfall node (no downstream nodes).")

        if impact["outfall_paths"]:
            st.markdown("**Discharge Path(s) to Outfall:**")
            for p in impact["outfall_paths"]:
                st.code(p, language=None)

        st.markdown("**Top Critical Junctions (Betweenness Centrality)**")
        st.dataframe(
            net_res["nodes_df"][["Location", "Type", "Total Throughflow (demo m³/s)", "Betweenness Centrality"]].head(6),
            width="stretch",
            hide_index=True,
        )

    st.subheader("Flagged Bottlenecks (>=85% Capacity)")
    if not net_res["bottlenecks_df"].empty:
        st.dataframe(net_res["bottlenecks_df"], width="stretch", hide_index=True)
    else:
        st.success("No segments exceed 85% capacity under the current network settings.")

    with st.expander("Starter Baseline 6-Node Network Verification (Preserved Module)"):
        starter_g = build_drainage_network()
        starter_bn = find_bottlenecks(starter_g)
        st.caption("Output from preserved starter `build_drainage_network()` and `find_bottlenecks()`:")
        st.dataframe(pd.DataFrame(starter_bn), width="stretch", hide_index=True)


def render_gis_risk_map(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
    zones_df: pd.DataFrame,
) -> None:
    """Full interactive Folium GIS risk map with tile switcher and drainage overlays."""
    score, label = calculate_risk(rainfall, water_level, drain_capacity)
    render_page_header(
        "GIS Flood-Risk & Drainage Map",
        "Interactive Folium spatial view of illustrative Chennai monitoring basins and drainage corridors.",
        label,
        score,
        zone,
    )
    render_simulated_notice(compact=True)

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.0, 1.0])
    with c1:
        tile_style = st.selectbox("Map Basemap", ["Dark Navy (CartoDB)", "OpenStreetMap"], index=0)
    with c2:
        focus_options = ["All Municipal Zones"] + list(ZONES.keys())
        focus_zone = st.selectbox("Focus Area", focus_options, index=0)
    with c3:
        show_drains = st.checkbox("Drainage Corridors", value=True)
    with c4:
        show_halos = st.checkbox("Risk Zone Halos", value=True)

    if focus_zone == "All Municipal Zones":
        c_lat, c_lon, zoom = 13.0650, 80.2550, 11
    else:
        c_lat, c_lon, zoom = ZONES[focus_zone]["lat"], ZONES[focus_zone]["lon"], 13

    muni_graph = build_municipal_drainage_network(rainfall, drain_capacity)
    try:
        folium_map = build_gis_risk_map(
            zones_df=zones_df,
            graph=muni_graph,
            center_lat=c_lat,
            center_lon=c_lon,
            zoom_start=zoom,
            show_drain_overlay=show_drains,
            show_risk_zones=show_halos,
            tile_style=tile_style,
        )
        st_folium(folium_map, use_container_width=True, height=500, returned_objects=[])
    except Exception as exc:
        st.error(f"GIS map rendering error: {exc}")

    st.caption(
        "Map Legend: Green = Low Risk (<25) • Amber = Moderate (25–49.9) • Orange = High (50–74.9) • "
        "Red = Critical (>=75). Coordinates and drain alignments are illustrative prototype placements."
    )
    st.dataframe(
        zones_df[["Zone", "Basin", "lat", "lon", "Rainfall (mm/hr)", "Water Level (cm)", "Drain Capacity (%)", "Risk Score", "Risk Level"]],
        width="stretch",
        hide_index=True,
    )


def render_what_if_simulation(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
) -> None:
    """Interactive What-If scenario testing: storm surges vs engineering interventions."""
    base_score, base_label = calculate_risk(rainfall, water_level, drain_capacity)
    render_page_header(
        "What-If Scenario Simulator",
        "Test hypothetical cloudbursts, drain blockages, desilting, and pumping interventions against current baseline.",
        base_label,
        base_score,
        zone,
    )
    render_simulated_notice(compact=True)

    base_graph = build_municipal_drainage_network(rainfall, drain_capacity)
    seg_choices = [d["segment_id"] for _, _, d in base_graph.edges(data=True)]

    col_ctrl, col_out = st.columns([1.0, 1.65])
    with col_ctrl:
        st.subheader("Scenario Parameters")
        sim_rain = st.slider("Hypothetical Rainfall (mm/hr)", 0, 180, min(180, int(rainfall + 35)))
        sim_water = st.slider("Initial Water Level (cm)", 0, 220, min(220, int(water_level + 15)))
        desilt_gain = st.slider("Pre-Storm Desilting Gain (+% cap)", 0, 35, 15)
        retention_pct = st.slider("Retention / Sponge Runoff Cut (%)", 0, 40, 10)
        pump_boost = st.slider("Emergency Pump Boost (%)", 0, 50, 20)
        blocked_segs = st.multiselect("Simulated Culvert Blockages", seg_choices, default=[])

    sim_res = run_what_if_scenario(
        base_rainfall=rainfall,
        base_water_level=water_level,
        base_drain_capacity=drain_capacity,
        sim_rainfall=sim_rain,
        sim_water_level=sim_water,
        desilting_gain_pct=desilt_gain,
        runoff_retention_pct=retention_pct,
        pump_boost_pct=pump_boost,
        blocked_edges=blocked_segs,
    )

    with col_out:
        if not sim_res["ok"]:
            st.error(sim_res["error"])
            return

        delta_risk = round(sim_res["sim_score"] - sim_res["base_score"], 1)
        delta_water = round(sim_res["sim_peak_water"] - sim_res["base_peak_water"], 1)
        delta_bn = sim_res["sim_bottlenecks"] - sim_res["base_bottlenecks"]

        s1, s2, s3 = st.columns(3)
        s1.metric("Scenario Risk Score", f"{sim_res['sim_score']}/100 ({sim_res['sim_label']})", f"{delta_risk:+.1f} vs baseline", delta_color="inverse")
        s2.metric("2-Hr Peak Water (Est.)", f"{sim_res['sim_peak_water']} cm", f"{delta_water:+.1f} cm", delta_color="inverse")
        s3.metric("Network Bottlenecks", f"{sim_res['sim_bottlenecks']}", f"{delta_bn:+d} vs baseline", delta_color="inverse")

        base_fc = sim_res["base_forecast_df"]
        sim_fc = sim_res["sim_forecast_df"]
        if not base_fc.empty and not sim_fc.empty:
            fig_cmp = go.Figure()
            fig_cmp.add_trace(go.Scatter(
                x=base_fc["Horizon"], y=base_fc["Predicted Water Level (cm)"],
                name="Baseline Water Level (cm)", mode="lines+markers", line=dict(color="#94a3b8", width=2.5, dash="dash"),
            ))
            fig_cmp.add_trace(go.Scatter(
                x=sim_fc["Horizon"], y=sim_fc["Predicted Water Level (cm)"],
                name="Simulated Scenario (cm)", mode="lines+markers", line=dict(color="#38bdf8", width=3),
            ))
            fig_cmp.add_hline(
                y=ZONES[zone]["critical_water_cm"],
                line_dash="dot",
                line_color="#ef4444",
                annotation_text="Zone Critical Level",
            )
            apply_dark_plotly_theme(fig_cmp, height=320, title="2-Hour Water-Level Comparison (Baseline vs. Scenario)")
            fig_cmp.update_yaxes(title_text="Predicted Water Level (cm)")
            st.plotly_chart(fig_cmp, width="stretch")

        st.subheader("Baseline vs. Simulated Scenario Matrix")
        st.dataframe(sim_res["comparison_df"], width="stretch", hide_index=True)

        st.subheader("Actionable Engineering Takeaways (Demo)")
        for rec in sim_res["recommendations"]:
            st.info(rec)


def render_alert_centre(
    zone: str,
    rainfall: float,
    water_level: float,
    drain_capacity: float,
    zones_df: pd.DataFrame,
) -> None:
    """Risk-based municipal alert triage, threshold tuning, and acknowledgement log."""
    score, label = calculate_risk(rainfall, water_level, drain_capacity)
    render_page_header(
        "Municipal Alert Centre (Simulated)",
        "Automated risk-triggered alerts across monitored zones and overloaded drainage segments.",
        label,
        score,
        zone,
    )
    render_simulated_notice(compact=True)

    # Primary active zone banner using preserved create_alert()
    primary_alert = create_alert(label, score, zone)
    if label == "Critical":
        st.error(primary_alert)
    elif label == "High":
        st.warning(primary_alert)
    elif label == "Moderate":
        st.info(primary_alert)
    else:
        st.success(primary_alert)

    t1, t2, t3 = st.columns([1.0, 1.0, 1.4])
    with t1:
        high_thresh = st.slider("High Alert Threshold (/100)", 35, 70, 50)
    with t2:
        crit_thresh = st.slider("Critical Alert Threshold (/100)", 60, 95, 75)
    with t3:
        sev_filter = st.multiselect(
            "Filter by Severity",
            ["Critical", "High", "Moderate", "Low"],
            default=["Critical", "High", "Moderate", "Low"],
        )

    muni_graph = build_municipal_drainage_network(rainfall, drain_capacity)
    net_res = analyze_municipal_network(muni_graph)
    alerts_df = evaluate_zone_alerts(
        zones_df=zones_df,
        bottlenecks_df=net_res["bottlenecks_df"],
        high_threshold=high_thresh,
        critical_threshold=crit_thresh,
    )

    if alerts_df.empty:
        st.success("No alerts generated.")
        return

    counts = alerts_df["Severity"].value_counts().to_dict()
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Critical Alerts", counts.get("Critical", 0))
    a2.metric("High Alerts", counts.get("High", 0))
    a3.metric("Moderate Alerts", counts.get("Moderate", 0))
    a4.metric("Low / Watchlist", counts.get("Low", 0))

    ack_set = st.session_state.setdefault("acknowledged_alerts", set())
    filtered_df = alerts_df[alerts_df["Severity"].isin(sev_filter)].copy()
    filtered_df["Acknowledged"] = filtered_df["Alert ID"].isin(ack_set)

    st.subheader("Active Simulated Alert Queue")
    st.dataframe(filtered_df, width="stretch", hide_index=True)

    ack_col1, ack_col2, ack_col3 = st.columns([1.5, 1.0, 1.2])
    with ack_col1:
        ack_choices = filtered_df["Alert ID"].tolist()
        to_ack = st.multiselect("Mark Alert IDs as Acknowledged (Demo Triage)", ack_choices, default=[i for i in ack_choices if i in ack_set])
    with ack_col2:
        st.write("")
        st.write("")
        if st.button("Apply Acknowledgements", width="stretch"):
            st.session_state["acknowledged_alerts"] = set(to_ack)
            st.rerun()
    with ack_col3:
        st.write("")
        st.write("")
        st.download_button(
            "Export Simulated Alerts (CSV)",
            data=filtered_df.to_csv(index=False).encode("utf-8"),
            file_name="drain_out_simulated_alerts.csv",
            mime="text/csv",
            width="stretch"
        )
