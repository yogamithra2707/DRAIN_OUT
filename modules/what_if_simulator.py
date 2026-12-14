"""What-if hydrological and drainage intervention scenario simulator."""

from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd

from modules.flood_prediction import calculate_risk, predict_flood_horizon
from modules.drainage_network import build_municipal_drainage_network, analyze_municipal_network


def run_what_if_scenario(
    base_rainfall: float,
    base_water_level: float,
    base_drain_capacity: float,
    sim_rainfall: float,
    sim_water_level: float,
    desilting_gain_pct: float = 0.0,
    runoff_retention_pct: float = 0.0,
    pump_boost_pct: float = 0.0,
    blocked_edges: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Compare baseline conditions against a modified storm and engineering scenario."""
    try:
        # Baseline evaluation
        base_score, base_label = calculate_risk(base_rainfall, base_water_level, base_drain_capacity)
        base_graph = build_municipal_drainage_network(base_rainfall, base_drain_capacity)
        base_net = analyze_municipal_network(base_graph)
        base_forecast = predict_flood_horizon(base_rainfall, base_water_level, base_drain_capacity)

        # Scenario adjustments (retention reduces effective rainfall load; desilting + pump boost lift capacity)
        effective_sim_rain = round(max(0.0, float(sim_rainfall) * (1.0 - runoff_retention_pct / 100.0)), 1)
        blockage_penalty = len(blocked_edges or []) * 7.5
        effective_sim_cap = float(
            np.clip(
                base_drain_capacity + desilting_gain_pct + (pump_boost_pct * 0.25) - blockage_penalty,
                5.0,
                100.0,
            )
        )

        sim_score, sim_label = calculate_risk(effective_sim_rain, sim_water_level, effective_sim_cap)
        sim_graph = build_municipal_drainage_network(
            rainfall_mm_hr=effective_sim_rain,
            drain_capacity_percent=base_drain_capacity,
            blocked_edges=blocked_edges,
            desilting_boost_pct=desilting_gain_pct,
            pump_boost_pct=pump_boost_pct,
        )
        sim_net = analyze_municipal_network(sim_graph)
        sim_forecast = predict_flood_horizon(effective_sim_rain, sim_water_level, effective_sim_cap)

        base_peak_water = (
            float(base_forecast["forecast_df"]["Predicted Water Level (cm)"].max())
            if base_forecast["ok"]
            else float(base_water_level)
        )
        sim_peak_water = (
            float(sim_forecast["forecast_df"]["Predicted Water Level (cm)"].max())
            if sim_forecast["ok"]
            else float(sim_water_level)
        )

        comparison_df = pd.DataFrame([
            {
                "Metric": "Effective Rainfall (mm/hr)",
                "Baseline": round(base_rainfall, 1),
                "Simulated Scenario": effective_sim_rain,
                "Delta": round(effective_sim_rain - base_rainfall, 1),
            },
            {
                "Metric": "Effective Drain Capacity (%)",
                "Baseline": round(base_drain_capacity, 1),
                "Simulated Scenario": round(effective_sim_cap, 1),
                "Delta": round(effective_sim_cap - base_drain_capacity, 1),
            },
            {
                "Metric": "Flood Risk Score (/100)",
                "Baseline": base_score,
                "Simulated Scenario": sim_score,
                "Delta": round(sim_score - base_score, 1),
            },
            {
                "Metric": "2-Hr Peak Water Level (cm, est.)",
                "Baseline": round(base_peak_water, 1),
                "Simulated Scenario": round(sim_peak_water, 1),
                "Delta": round(sim_peak_water - base_peak_water, 1),
            },
            {
                "Metric": "Network Bottlenecks (count)",
                "Baseline": base_net["bottleneck_count"],
                "Simulated Scenario": sim_net["bottleneck_count"],
                "Delta": sim_net["bottleneck_count"] - base_net["bottleneck_count"],
            },
        ])

        recommendations = _generate_recommendations(
            sim_score,
            sim_net["bottleneck_count"],
            desilting_gain_pct,
            pump_boost_pct,
            blocked_edges or [],
        )

        return {
            "ok": True,
            "base_score": base_score,
            "base_label": base_label,
            "sim_score": sim_score,
            "sim_label": sim_label,
            "effective_sim_rain": effective_sim_rain,
            "effective_sim_cap": round(effective_sim_cap, 1),
            "base_peak_water": round(base_peak_water, 1),
            "sim_peak_water": round(sim_peak_water, 1),
            "base_bottlenecks": base_net["bottleneck_count"],
            "sim_bottlenecks": sim_net["bottleneck_count"],
            "base_forecast_df": base_forecast["forecast_df"] if base_forecast["ok"] else pd.DataFrame(),
            "sim_forecast_df": sim_forecast["forecast_df"] if sim_forecast["ok"] else pd.DataFrame(),
            "sim_segments_df": sim_net["segments_df"],
            "comparison_df": comparison_df,
            "recommendations": recommendations,
            "error": None,
        }
    except Exception as exc:
        return {"ok": False, "error": f"What-if simulation failed: {exc}"}


def _generate_recommendations(
    sim_score: float,
    bottlenecks: int,
    desilting_gain_pct: float,
    pump_boost_pct: float,
    blocked_edges: List[str],
) -> List[str]:
    recs: List[str] = []
    if blocked_edges:
        recs.append(
            f"Clear simulated blockages on {len(blocked_edges)} segment(s) ({', '.join(blocked_edges[:2])}) "
            "to relieve upstream junction surcharge."
        )
    if bottlenecks > 0:
        recs.append(
            f"{bottlenecks} drainage segment(s) exceed 85% utilization; pre-position mobile dewatering pumps."
        )
    if sim_score >= 75 and pump_boost_pct < 20:
        recs.append("Risk reaches Critical (>=75): simulate boosting pumping capacity by >=25% or adding retention.")
    if desilting_gain_pct < 15 and sim_score >= 50:
        recs.append("Pre-monsoon desilting (+15% to +25% capacity) substantially lowers downstream surcharge risk.")
    if not recs:
        recs.append("Simulated interventions keep drainage corridors within safe operating margins.")
    return recs
