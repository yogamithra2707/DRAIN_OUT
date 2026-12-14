"""Transparent heuristic flood-risk scoring and prototype Scikit-learn nowcasting."""

from typing import Dict, Any, Tuple, List
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def _risk_label_from_score(score: float) -> str:
    if score < 25:
        return "Low"
    if score < 50:
        return "Moderate"
    if score < 75:
        return "High"
    return "Critical"


def calculate_risk(
    rainfall_mm_hr: float,
    water_level_cm: float,
    drain_capacity_percent: float,
) -> Tuple[float, str]:
    """Transparent heuristic demo score.

    This is NOT a trained ML model or an operational flood forecast.
    Calibrate with local historical data before making predictive claims.
    """
    rain = max(0.0, float(rainfall_mm_hr))
    water = max(0.0, float(water_level_cm))
    cap = float(np.clip(drain_capacity_percent, 0.0, 100.0))

    rainfall_component = min(rain / 150.0, 1.0) * 40.0
    water_component = min(water / 200.0, 1.0) * 40.0
    capacity_component = (1.0 - cap / 100.0) * 20.0
    score = round(rainfall_component + water_component + capacity_component, 1)

    return score, _risk_label_from_score(score)


def explain_risk_components(
    rainfall_mm_hr: float,
    water_level_cm: float,
    drain_capacity_percent: float,
) -> Dict[str, Any]:
    """Return a full, auditable breakdown of the heuristic flood-risk formula."""
    rain = max(0.0, float(rainfall_mm_hr))
    water = max(0.0, float(water_level_cm))
    cap = float(np.clip(drain_capacity_percent, 0.0, 100.0))

    rain_pts = round(min(rain / 150.0, 1.0) * 40.0, 2)
    water_pts = round(min(water / 200.0, 1.0) * 40.0, 2)
    cap_pts = round((1.0 - cap / 100.0) * 20.0, 2)
    total = round(rain_pts + water_pts + cap_pts, 1)
    label = _risk_label_from_score(total)

    components_df = pd.DataFrame([
        {
            "Factor": "Rainfall Intensity",
            "Input Value": f"{rain:.1f} mm/hr",
            "Max Weight": 40.0,
            "Contribution (pts)": rain_pts,
            "Share of Score (%)": round((rain_pts / total * 100.0) if total > 0 else 0.0, 1),
            "Formula": "min(rainfall / 150, 1) × 40",
        },
        {
            "Factor": "Water Level",
            "Input Value": f"{water:.1f} cm",
            "Max Weight": 40.0,
            "Contribution (pts)": water_pts,
            "Share of Score (%)": round((water_pts / total * 100.0) if total > 0 else 0.0, 1),
            "Formula": "min(water_level / 200, 1) × 40",
        },
        {
            "Factor": "Drainage Capacity Deficit",
            "Input Value": f"{cap:.1f}% available",
            "Max Weight": 20.0,
            "Contribution (pts)": cap_pts,
            "Share of Score (%)": round((cap_pts / total * 100.0) if total > 0 else 0.0, 1),
            "Formula": "(1 − drain_capacity / 100) × 20",
        },
    ])

    return {
        "score": total,
        "label": label,
        "components_df": components_df,
        "formula_summary": (
            f"Risk Score = {rain_pts:.1f} (Rain) + {water_pts:.1f} (Water) + "
            f"{cap_pts:.1f} (Drain Deficit) = {total:.1f} / 100 [{label}]"
        ),
    }


_CACHED_MODEL_BUNDLE: Dict[str, Any] = {}


def train_demo_nowcast_model(force_retrain: bool = False) -> Dict[str, Any]:
    """Train a prototype Scikit-learn RandomForestRegressor on synthetic coupled data.

    Clearly intended for SIH26085 demonstration; replace synthetic samples with
    verified historical gauge & drainage logs prior to operational deployment.
    """
    if _CACHED_MODEL_BUNDLE and not force_retrain:
        return _CACHED_MODEL_BUNDLE

    rng = np.random.default_rng(2026)
    n_samples = 750

    rainfall = rng.uniform(0.0, 150.0, n_samples)
    water_level = rng.uniform(5.0, 195.0, n_samples)
    drain_capacity = rng.uniform(10.0, 100.0, n_samples)
    soil_saturation = np.clip(30.0 + 0.28 * water_level + 0.18 * rainfall + rng.normal(0, 6, n_samples), 15.0, 100.0)
    imperviousness = rng.uniform(0.55, 0.92, n_samples)
    horizon_min = rng.choice([15, 30, 60, 90, 120], size=n_samples)

    # Nonlinear hydrological coupling target: projected water level (cm) at horizon_min
    inflow_rate = (rainfall / 150.0) * (0.65 + 0.55 * imperviousness) * (0.65 + 0.45 * (soil_saturation / 100.0))
    drainage_relief = (drain_capacity / 100.0) * 0.58
    net_rise_per_hr = (inflow_rate - drainage_relief) * 48.0
    projected_water = np.clip(
        water_level + net_rise_per_hr * (horizon_min / 60.0) + rng.normal(0.0, 3.2, n_samples),
        0.0,
        240.0,
    )

    feature_names: List[str] = [
        "rainfall_mm_hr",
        "water_level_cm",
        "drain_capacity_pct",
        "soil_saturation_pct",
        "imperviousness",
        "horizon_min",
    ]
    X = pd.DataFrame({
        "rainfall_mm_hr": rainfall,
        "water_level_cm": water_level,
        "drain_capacity_pct": drain_capacity,
        "soil_saturation_pct": soil_saturation,
        "imperviousness": imperviousness,
        "horizon_min": horizon_min,
    })

    X_train, X_test, y_train, y_test = train_test_split(X, projected_water, test_size=0.22, random_state=42)

    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("regressor", RandomForestRegressor(n_estimators=110, max_depth=10, random_state=42, n_jobs=1)),
    ])
    pipeline.fit(X_train, y_train)
    preds = pipeline.predict(X_test)

    mae = float(mean_absolute_error(y_test, preds))
    r2 = float(r2_score(y_test, preds))

    importances = pipeline.named_steps["regressor"].feature_importances_
    importance_df = pd.DataFrame({
        "Feature": [
            "Rainfall Intensity (mm/hr)",
            "Current Water Level (cm)",
            "Drain Capacity (%)",
            "Soil Saturation (%)",
            "Surface Imperviousness",
            "Forecast Horizon (min)",
        ],
        "Importance": np.round(importances * 100.0, 1),
    }).sort_values("Importance", ascending=False)

    bundle = {
        "pipeline": pipeline,
        "feature_names": feature_names,
        "mae_cm": round(mae, 2),
        "r2_score": round(r2, 3),
        "n_train": len(X_train),
        "n_test": len(X_test),
        "importance_df": importance_df,
        "model_note": (
            "Prototype Scikit-learn RandomForestRegressor trained on 750 synthetic rainfall-drainage "
            "coupling samples (not calibrated on live municipal flood logs)."
        ),
    }
    _CACHED_MODEL_BUNDLE.clear()
    _CACHED_MODEL_BUNDLE.update(bundle)
    return bundle


def predict_flood_horizon(
    rainfall_mm_hr: float,
    water_level_cm: float,
    drain_capacity_percent: float,
    soil_saturation_pct: float = 68.0,
    imperviousness: float = 0.82,
    rainfall_trend_pct: float = 0.0,
) -> Dict[str, Any]:
    """Generate +15 to +120 min prototype water-level and risk nowcast."""
    try:
        bundle = train_demo_nowcast_model()
        pipeline: Pipeline = bundle["pipeline"]
        horizons = [0, 15, 30, 60, 90, 120]
        rows = []

        current_score, current_label = calculate_risk(rainfall_mm_hr, water_level_cm, drain_capacity_percent)
        rows.append({
            "Horizon": "Now (+0m)",
            "Minutes Ahead": 0,
            "Assumed Rainfall (mm/hr)": round(float(rainfall_mm_hr), 1),
            "Predicted Water Level (cm)": round(float(water_level_cm), 1),
            "Predicted Risk Score": current_score,
            "Predicted Risk Level": current_label,
            "Confidence Band (±cm)": 0.0,
        })

        for m in horizons[1:]:
            adj_rain = float(np.clip(rainfall_mm_hr * (1.0 + (rainfall_trend_pct / 100.0) * (m / 120.0)), 0.0, 200.0))
            X_in = pd.DataFrame([{
                "rainfall_mm_hr": adj_rain,
                "water_level_cm": float(water_level_cm),
                "drain_capacity_pct": float(drain_capacity_percent),
                "soil_saturation_pct": float(soil_saturation_pct),
                "imperviousness": float(imperviousness),
                "horizon_min": float(m),
            }])
            pred_water = float(np.clip(pipeline.predict(X_in)[0], 0.0, 240.0))
            # Effective capacity degrades slightly if water approaches surcharge levels
            eff_cap = float(np.clip(drain_capacity_percent - max(0.0, (pred_water - water_level_cm) * 0.15), 5.0, 100.0))
            pred_score, pred_label = calculate_risk(adj_rain, pred_water, eff_cap)
            band = round(bundle["mae_cm"] * (0.7 + 0.55 * (m / 120.0)), 1)
            rows.append({
                "Horizon": f"+{m} min",
                "Minutes Ahead": m,
                "Assumed Rainfall (mm/hr)": round(adj_rain, 1),
                "Predicted Water Level (cm)": round(pred_water, 1),
                "Predicted Risk Score": pred_score,
                "Predicted Risk Level": pred_label,
                "Confidence Band (±cm)": band,
            })

        return {
            "ok": True,
            "forecast_df": pd.DataFrame(rows),
            "model_metrics": {
                "mae_cm": bundle["mae_cm"],
                "r2_score": bundle["r2_score"],
                "n_train": bundle["n_train"],
                "n_test": bundle["n_test"],
            },
            "importance_df": bundle["importance_df"],
            "model_note": bundle["model_note"],
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "forecast_df": pd.DataFrame(),
            "model_metrics": {},
            "importance_df": pd.DataFrame(),
            "model_note": "",
            "error": f"Nowcast prediction failed: {exc}",
        }
