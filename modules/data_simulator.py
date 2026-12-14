"""Simulated IoT sensor, rainfall, water-level, and CSV ingestion utilities."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional
import numpy as np
import pandas as pd

from modules.config import ZONES
from modules.flood_prediction import calculate_risk


def generate_monitoring_data(
    current_rainfall: float,
    current_water_level: float,
    points: int = 24,
    seed: int = 42,
) -> pd.DataFrame:
    """Create clearly simulated time-series data for the dashboard.

    Preserves the starter signature while validating input bounds.
    """
    safe_points = max(int(points), 2)
    safe_rain = float(np.clip(current_rainfall, 0.0, 250.0))
    safe_water = float(np.clip(current_water_level, 0.0, 300.0))

    rng = np.random.default_rng(seed)
    now = datetime.now().replace(second=0, microsecond=0)
    times = [now - timedelta(minutes=5 * (safe_points - 1 - i)) for i in range(safe_points)]

    rainfall = np.clip(rng.normal(safe_rain, max(2.0, safe_rain * 0.12), safe_points), 0.0, 200.0)
    water = np.clip(safe_water + np.cumsum(rng.normal(0.2, 1.2, safe_points)), 0.0, 250.0)
    rainfall[-1] = safe_rain
    water[-1] = safe_water

    return pd.DataFrame({
        "time": times,
        "rainfall_mm_hr": np.round(rainfall, 1),
        "water_level_cm": np.round(water, 1),
    })


def generate_sensor_stream(
    zone_name: str,
    current_rainfall: float,
    current_water_level: float,
    current_drain_capacity: float,
    points: int = 36,
    tick: int = 0,
) -> pd.DataFrame:
    """Generate a richer simulated telemetry stream for Live Monitoring."""
    zone_cfg = ZONES.get(zone_name, next(iter(ZONES.values())))
    seed = abs(hash((zone_name, tick))) % (2**31)
    rng = np.random.default_rng(seed)

    safe_points = max(int(points), 6)
    now = datetime.now().replace(second=0, microsecond=0)
    times = [now - timedelta(minutes=5 * (safe_points - 1 - i)) for i in range(safe_points)]

    rain_target = float(np.clip(current_rainfall, 0.0, 200.0))
    water_target = float(np.clip(current_water_level, 0.0, 250.0))
    cap_target = float(np.clip(current_drain_capacity, 5.0, 100.0))

    # Build smooth upward/downward trajectory ending at current simulated sensor reading
    t_norm = np.linspace(0.0, 1.0, safe_points)
    rain_base = np.maximum(0.0, rain_target * (0.65 + 0.35 * t_norm))
    rainfall = np.clip(rain_base + rng.normal(0.0, max(1.8, rain_target * 0.09), safe_points), 0.0, 200.0)

    water_start = max(10.0, water_target * 0.72)
    water_base = water_start + (water_target - water_start) * (t_norm ** 1.15)
    water = np.clip(water_base + rng.normal(0.0, 2.2, safe_points), 0.0, 250.0)

    cap_start = min(100.0, cap_target + 10.0)
    cap_base = cap_start - (cap_start - cap_target) * t_norm
    drain_capacity = np.clip(cap_base + rng.normal(0.0, 1.5, safe_points), 5.0, 100.0)

    rainfall[-1] = round(rain_target, 1)
    water[-1] = round(water_target, 1)
    drain_capacity[-1] = round(cap_target, 1)

    imperviousness = float(zone_cfg.get("imperviousness", 0.8))
    runoff_m3_s = np.round((rainfall / 36.0) * imperviousness * 4.2, 2)
    drain_load_pct = np.round(np.clip((100.0 - drain_capacity) * 0.55 + (rainfall / 150.0) * 55.0, 5.0, 100.0), 1)
    soil_saturation_pct = np.round(np.clip(38.0 + (water / 200.0) * 42.0 + (rainfall / 150.0) * 18.0, 15.0, 99.0), 1)

    risk_scores = [
        calculate_risk(r, w, c)[0]
        for r, w, c in zip(rainfall, water, drain_capacity)
    ]

    return pd.DataFrame({
        "time": times,
        "sensor_id": zone_cfg["sensor_id"],
        "rainfall_mm_hr": np.round(rainfall, 1),
        "water_level_cm": np.round(water, 1),
        "drain_capacity_pct": np.round(drain_capacity, 1),
        "drain_load_pct": drain_load_pct,
        "runoff_m3_s": runoff_m3_s,
        "soil_saturation_pct": soil_saturation_pct,
        "risk_score": risk_scores,
        "data_source": "Simulated IoT Feed",
    })


def generate_multi_zone_snapshot(
    active_zone: str,
    rainfall_mm_hr: float,
    water_level_cm: float,
    drain_capacity_pct: float,
    tick: int = 0,
) -> pd.DataFrame:
    """Return a simulated snapshot across all municipal monitoring zones.

    The active zone matches the user's manual/preset controls exactly; sibling zones
    apply deterministic spatial offsets and light sensor jitter so the city-wide
    comparison stays reactive yet realistic.
    """
    rng = np.random.default_rng(100 + tick)
    rows = []

    for zone_name, cfg in ZONES.items():
        is_active = zone_name == active_zone
        if is_active:
            r = float(np.clip(rainfall_mm_hr, 0.0, 200.0))
            w = float(np.clip(water_level_cm, 0.0, 250.0))
            c = float(np.clip(drain_capacity_pct, 0.0, 100.0))
        else:
            jitter_r = float(rng.normal(0.0, 2.5))
            jitter_w = float(rng.normal(0.0, 3.0))
            jitter_c = float(rng.normal(0.0, 2.0))
            r = float(np.clip(rainfall_mm_hr + cfg["rainfall_offset"] + jitter_r, 0.0, 200.0))
            w = float(np.clip(water_level_cm + cfg["water_offset"] + jitter_w, 0.0, 250.0))
            c = float(np.clip(drain_capacity_pct + cfg["capacity_offset"] + jitter_c, 5.0, 100.0))

        score, label = calculate_risk(r, w, c)
        rows.append({
            "Zone": zone_name,
            "Short Name": cfg["short_name"],
            "Basin": cfg["basin"],
            "Sensor ID": cfg["sensor_id"],
            "lat": cfg["lat"],
            "lon": cfg["lon"],
            "Rainfall (mm/hr)": round(r, 1),
            "Water Level (cm)": round(w, 1),
            "Critical Threshold (cm)": cfg["critical_water_cm"],
            "Drain Capacity (%)": round(c, 1),
            "Risk Score": score,
            "Risk Level": label,
            "Population Exposed (est.)": cfg["population_exposed"],
            "Telemetry Status": "Simulated Online",
            "Active Selection": is_active,
        })

    return pd.DataFrame(rows)


def load_sample_data(csv_path: Optional[str] = None) -> Dict[str, Any]:
    """Safely load sample_data.csv with explicit error handling and fallback."""
    target = Path(csv_path) if csv_path else Path(__file__).resolve().parent.parent / "data" / "sample_data.csv"
    try:
        if not target.exists():
            return {"ok": False, "df": pd.DataFrame(), "error": f"Sample CSV not found at {target}"}
        df = pd.read_csv(target)
        expected_cols = {"timestamp", "rainfall_mm_hr", "water_level_cm", "drain_capacity_percent"}
        missing = expected_cols - set(df.columns)
        if missing:
            return {
                "ok": False,
                "df": df,
                "error": f"Sample CSV is missing expected columns: {', '.join(sorted(missing))}",
            }
        return {"ok": True, "df": df, "error": None}
    except Exception as exc:
        return {"ok": False, "df": pd.DataFrame(), "error": f"Failed to read sample CSV: {exc}"}
