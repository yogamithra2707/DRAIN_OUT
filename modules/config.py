"""Central configuration, illustrative municipal zones, and theme constants for DRAIN OUT."""

from typing import Dict, Any, List

APP_TITLE = "DRAIN OUT"
APP_SUBTITLE = "URBAN FLOOD NOWCASTING & DRAINAGE INTELLIGENCE | TEAM HYDROSYNC | MH26-12"

SIMULATED_DATA_NOTICE = (
    "SIMULATED DATA MODE: All sensor readings, time-series streams, GIS coordinates, "
    "drainage capacities, and ML nowcasts shown here are simulated for prototype demonstration. "
    "No physical ESP32 hardware or live municipal telemetry feed is connected."
)

NAV_PAGES: List[str] = [
    "Catchment Grid Model",
    "Overview",
    "Live Monitoring",
    "Flood Prediction",
    "Drainage Network",
    "GIS Risk Map",
    "What-if Simulation",
    "Alert Centre",
]

RISK_COLORS: Dict[str, str] = {
    "Low": "#22c55e",
    "Moderate": "#f59e0b",
    "High": "#f97316",
    "Critical": "#ef4444",
}

THEME: Dict[str, str] = {
    "bg_primary": "#070e1b",
    "bg_sidebar": "#0d172a",
    "bg_card": "#132238",
    "bg_card_elevated": "#182b47",
    "border": "#243b5e",
    "accent": "#38bdf8",
    "accent_secondary": "#60a5fa",
    "text_primary": "#edf4ff",
    "text_muted": "#9fb3d1",
}

# Illustrative monitoring zones (demo coordinates around Chennai; not verified field sensors)
ZONES: Dict[str, Dict[str, Any]] = {
    "Chennai - Zone A": {
        "short_name": "Zone A",
        "basin": "Central Cooum / Egmore Corridor",
        "lat": 13.0827,
        "lon": 80.2707,
        "sensor_id": "SIM-IOT-CHN-A01",
        "critical_water_cm": 120.0,
        "baseline_capacity_pct": 65.0,
        "population_exposed": 48500,
        "rainfall_offset": 0.0,
        "water_offset": 0.0,
        "capacity_offset": 0.0,
        "imperviousness": 0.84,
    },
    "Chennai - Zone B": {
        "short_name": "Zone B",
        "basin": "Adyar / T. Nagar Sub-Basin",
        "lat": 13.0604,
        "lon": 80.2496,
        "sensor_id": "SIM-IOT-CHN-B02",
        "critical_water_cm": 115.0,
        "baseline_capacity_pct": 72.0,
        "population_exposed": 56200,
        "rainfall_offset": -7.0,
        "water_offset": -14.0,
        "capacity_offset": 7.0,
        "imperviousness": 0.78,
    },
    "Chennai - Zone C": {
        "short_name": "Zone C",
        "basin": "North Basin / Perambur Drain",
        "lat": 13.1067,
        "lon": 80.2206,
        "sensor_id": "SIM-IOT-CHN-C03",
        "critical_water_cm": 110.0,
        "baseline_capacity_pct": 78.0,
        "population_exposed": 39400,
        "rainfall_offset": -14.0,
        "water_offset": -24.0,
        "capacity_offset": 13.0,
        "imperviousness": 0.71,
    },
    "Chennai - Zone D": {
        "short_name": "Zone D",
        "basin": "Velachery / Pallikaranai Edge",
        "lat": 12.9815,
        "lon": 80.2180,
        "sensor_id": "SIM-IOT-CHN-D04",
        "critical_water_cm": 105.0,
        "baseline_capacity_pct": 58.0,
        "population_exposed": 64000,
        "rainfall_offset": 8.0,
        "water_offset": 16.0,
        "capacity_offset": -9.0,
        "imperviousness": 0.88,
    },
    "Chennai - Zone E": {
        "short_name": "Zone E",
        "basin": "Ennore / Coastal Outfall",
        "lat": 13.1480,
        "lon": 80.2950,
        "sensor_id": "SIM-IOT-CHN-E05",
        "critical_water_cm": 125.0,
        "baseline_capacity_pct": 70.0,
        "population_exposed": 31800,
        "rainfall_offset": -4.0,
        "water_offset": -8.0,
        "capacity_offset": 4.0,
        "imperviousness": 0.75,
    },
}

SCENARIO_PRESETS: Dict[str, Dict[str, Any]] = {
    "Custom (Manual Controls)": {
        "description": "Use the sidebar sliders directly to test custom rainfall, water-level, and capacity conditions.",
        "rainfall": None,
        "water_level": None,
        "drain_capacity": None,
    },
    "Normal Monsoon (Light Rain)": {
        "description": "Moderate steady rain with healthy drain clearance across most sub-basins.",
        "rainfall": 26,
        "water_level": 52,
        "drain_capacity": 82,
    },
    "Heavy Urban Downpour": {
        "description": "Sustained intense rainfall straining mid-corridor culverts and raising water levels.",
        "rainfall": 82,
        "water_level": 115,
        "drain_capacity": 52,
    },
    "Severe Cloudburst + Drain Siltation": {
        "description": "Extreme rainfall coupled with silted drainage capacity requiring urgent response.",
        "rainfall": 132,
        "water_level": 162,
        "drain_capacity": 32,
    },
}
