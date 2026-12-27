"""DRAIN OUT — Urban Flood Nowcasting & Drainage Intelligence Dashboard (Maatram HackForge MH26-12)."""

import streamlit as st

from modules.config import APP_TITLE, NAV_PAGES, SCENARIO_PRESETS, ZONES
from modules.data_simulator import generate_multi_zone_snapshot
from modules.flood_prediction import calculate_risk
from modules.ui_components import inject_theme_css
from modules.views import (
    render_catchment_grid_model,
    render_overview,
    render_live_monitoring,
    render_flood_prediction,
    render_drainage_network,
    render_gis_risk_map,
    render_what_if_simulation,
    render_alert_centre,
)


st.set_page_config(
    page_title="DRAIN OUT | Urban Flood Nowcasting (Team HydroSync)",
    page_icon="🌧️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

if "sim_tick" not in st.session_state:
    st.session_state["sim_tick"] = 0
if "acknowledged_alerts" not in st.session_state:
    st.session_state["acknowledged_alerts"] = set()
if "rainfall_val" not in st.session_state:
    st.session_state["rainfall_val"] = 45
if "water_val" not in st.session_state:
    st.session_state["water_val"] = 85
if "capacity_val" not in st.session_state:
    st.session_state["capacity_val"] = 65
if "last_preset" not in st.session_state:
    st.session_state["last_preset"] = "Custom (Manual Controls)"


def _apply_preset_if_changed(preset_name: str) -> None:
    if preset_name != st.session_state["last_preset"]:
        st.session_state["last_preset"] = preset_name
        preset = SCENARIO_PRESETS.get(preset_name, {})
        if preset.get("rainfall") is not None:
            st.session_state["rainfall_val"] = preset["rainfall"]
            st.session_state["water_val"] = preset["water_level"]
            st.session_state["capacity_val"] = preset["drain_capacity"]


with st.sidebar:
    st.markdown(f"## 🌧️ {APP_TITLE}")
    st.caption("Maatram HackForge (MH26-12) • Team HydroSync • Municipal Command")

    selected_page = st.radio(
        "Dashboard Navigation",
        NAV_PAGES,
        index=0,
    )

    st.divider()
    st.subheader("Simulated Sensor Controls")
    zone = st.selectbox("Monitoring Zone", list(ZONES.keys()), index=0)

    preset_name = st.selectbox("Scenario Preset", list(SCENARIO_PRESETS.keys()), index=0)
    _apply_preset_if_changed(preset_name)
    st.caption(SCENARIO_PRESETS[preset_name]["description"])

    rainfall = st.slider("Rainfall Intensity (mm/hr)", 0, 150, key="rainfall_val")
    water_level = st.slider("Water Level (cm)", 0, 200, key="water_val")
    drain_capacity = st.slider("Available Drain Capacity (%)", 0, 100, key="capacity_val")

    sidebar_score, sidebar_label = calculate_risk(rainfall, water_level, drain_capacity)
    st.metric("Active Zone Risk (Sim)", sidebar_label, f"{sidebar_score:.1f}/100")
    st.caption("Demo mode: sliders & presets drive simulated telemetry across all views.")


try:
    tick = st.session_state.get("sim_tick", 0)
    zones_df = generate_multi_zone_snapshot(
        active_zone=zone,
        rainfall_mm_hr=rainfall,
        water_level_cm=water_level,
        drain_capacity_pct=drain_capacity,
        tick=tick,
    )

    if selected_page == "Catchment Grid Model":
        render_catchment_grid_model()
    elif selected_page == "Overview":
        render_overview(zone, rainfall, water_level, drain_capacity, zones_df, tick)
    elif selected_page == "Live Monitoring":
        render_live_monitoring(zone, rainfall, water_level, drain_capacity, zones_df)
    elif selected_page == "Flood Prediction":
        render_flood_prediction(zone, rainfall, water_level, drain_capacity)
    elif selected_page == "Drainage Network":
        render_drainage_network(zone, rainfall, drain_capacity, water_level)
    elif selected_page == "GIS Risk Map":
        render_gis_risk_map(zone, rainfall, water_level, drain_capacity, zones_df)
    elif selected_page == "What-if Simulation":
        render_what_if_simulation(zone, rainfall, water_level, drain_capacity)
    elif selected_page == "Alert Centre":
        render_alert_centre(zone, rainfall, water_level, drain_capacity, zones_df)

except Exception as exc:
    st.error(f"An unexpected dashboard error occurred while rendering '{selected_page}': {exc}")
    st.info("Try adjusting the sidebar controls or refreshing the application.")

st.divider()
st.caption(
    "DRAIN OUT (Team HydroSync • Maatram HackForge MH26-12) combines a calibrated 30-node Velachery "
    "physics + XGBoost digital twin with city-wide scenario simulations."
)
