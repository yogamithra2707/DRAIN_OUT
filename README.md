# DRAIN OUT – Urban Flood Nowcasting & Drainage Intelligence

**Team:** TECH SPRINTS  
**SIH Problem Statement:** SIH26085 – Urban Flood Nowcasting System (Drainage and Rainfall Coupling)

## Overview
DRAIN OUT is an interactive municipal flood-monitoring and drainage intelligence prototype built with Python, Streamlit, Pandas, NumPy, Plotly, Scikit-learn, NetworkX, and Folium. It couples simulated rainfall, water-level telemetry, stormwater drainage capacity, spatial GIS risk layers, and what-if engineering interventions into a dark navy command-centre interface.

## Dashboard Navigation & Features
0. **Catchment Grid Model** — Interactive 10×10 catchment inundation grid (`C000`–`C099`), `SIMULATE` tools (`Water Surge`, `Blockages`, `Dep/Silt`, `Manual`), `LAYERS` toggles (`Elevation`, `Vectors`, `Roads`, `Stations`, `Radar`, `Risk`), `0–360 min` playback scrubber (`Play/Pause/1x/2x/5x`), NetworkX emergency safe navigation, 6 underground virtual storage tanks (`D01`–`D06`), mass-conservation water balance tracker, field station fleet table, and one-click `.docx` Advisory Report export.
1. **Overview** — Multi-zone KPI strip (rainfall, water level, drain capacity, flood risk), coupled rainfall/water-level trajectory, zone risk comparison, GIS basin preview, and active advisory summary.
2. **Live Monitoring** — Simulated IoT sensor telemetry stream with interactive tick stepping, drain load, surface runoff, soil saturation, CSV telemetry export, and `data/sample_data.csv` reference viewer.
3. **Flood Prediction** —
   - **Transparent Heuristic Risk Engine**: Auditable weighted breakdown (Rainfall 40 pts, Water Level 40 pts, Drainage Capacity Deficit 20 pts) with formula trace.
   - **Prototype Scikit-learn Nowcast**: `RandomForestRegressor` pipeline trained on 750 synthetic rainfall–drainage coupling samples projecting +15 to +120 min water levels, `R²` / `MAE` metrics, and feature importances.
4. **Drainage Network** — NetworkX directed stormwater graph with topological flow propagation, >=85% utilization bottleneck detection, betweenness centrality, downstream cascade & outfall path tracing, and interactive blockage/desilting/pump simulations.
5. **GIS Risk Map** — Interactive Folium map (`Dark Navy (CARTO)` / `OpenStreetMap`) displaying illustrative Chennai monitoring zones, risk halos, and color-coded drainage corridors.
6. **What-if Simulation** — Side-by-side baseline vs. scenario comparison for storm intensification, culvert blockages, pre-storm desilting, sponge/retention runoff reduction, and emergency pump boosts.
7. **Alert Centre** — Configurable risk-threshold alert queue across zones and drainage bottlenecks with severity filtering, demo triage acknowledgements, and CSV log export.

## Important Data and Safety Notice
This application currently uses **simulated sensor readings, illustrative GIS coordinates, and prototype heuristic/synthetic-ML models**. It does not connect to physical ESP32 hardware, live municipal gauges, verified stormwater CAD/GIS maps, or official emergency warning systems. Do not use its outputs for real-world emergency or public-safety decisions.

## Requirements
- Python 3.11+ (tested on Python 3.14)
- pip

## Run Locally (Windows)
```cmd
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).

## Project Structure
```text
DRAIN-OUT/
├── app.py
├── requirements.txt
├── README.md
├── modules/
│   ├── __init__.py
│   ├── config.py
│   ├── data_simulator.py
│   ├── flood_prediction.py
│   ├── drainage_network.py
│   ├── gis_map.py
│   ├── what_if_simulator.py
│   ├── alert_system.py
│   ├── ui_components.py
│   └── views.py
├── data/
│   └── sample_data.csv
├── assets/
└── database/
```

## Planned Operational Roadmap
1. Integrate verified IMD / municipal rain-gauge and tide telemetry feeds.
2. Import authoritative LiDAR DEM, road network, and stormwater drainage GIS shapefiles.
3. Calibrate and validate the Scikit-learn nowcasting pipeline against historical flood logs.
4. Connect live ESP32 ultrasonic water-level and flow sensor nodes via MQTT/HTTP.
5. Integrate role-based municipal dispatch and CAP-compliant alert workflows.

## Team
TECH SPRINTS – Smart India Hackathon 2026
