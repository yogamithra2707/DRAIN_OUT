"""Folium GIS map builder for municipal flood risk, simulated sensors, and drainage corridors."""

from typing import Optional
import folium
import networkx as nx
import pandas as pd

from modules.config import RISK_COLORS


def build_gis_risk_map(
    zones_df: pd.DataFrame,
    graph: Optional[nx.DiGraph] = None,
    center_lat: float = 13.0700,
    center_lon: float = 80.2550,
    zoom_start: int = 12,
    show_drain_overlay: bool = True,
    show_risk_zones: bool = True,
    tile_style: str = "CartoDB dark_matter",
) -> folium.Map:
    """Build an interactive Folium map with dark navy/slate municipal GIS layers.

    All plotted points and drainage corridors are illustrative prototype data.
    """
    dark_url = "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
    dark_attr = "&copy; OpenStreetMap contributors &copy; CARTO"

    if tile_style == "OpenStreetMap":
        m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start, tiles="OpenStreetMap", control_scale=True)
        folium.TileLayer(tiles=dark_url, attr=dark_attr, name="Dark Navy (CARTO)").add_to(m)
    else:
        m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_start, tiles=None, control_scale=True)
        folium.TileLayer(tiles=dark_url, attr=dark_attr, name="Dark Navy (CARTO)").add_to(m)
        folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(m)

    if show_drain_overlay and graph is not None:
        drain_group = folium.FeatureGroup(name="Illustrative Drainage Network")
        for src, dst, data in graph.edges(data=True):
            s_node = graph.nodes[src]
            d_node = graph.nodes[dst]
            util = float(data.get("utilization", 0.0))
            if util >= 100.0:
                edge_color = "#ef4444"
            elif util >= 85.0:
                edge_color = "#f97316"
            elif util >= 70.0:
                edge_color = "#f59e0b"
            else:
                edge_color = "#38bdf8"

            popup_html = (
                f"<b>Drain Segment (Demo):</b> {s_node['label']} → {d_node['label']}<br>"
                f"<b>Flow / Capacity:</b> {data.get('flow', 0)} / {data.get('capacity', 0)} demo m³/s<br>"
                f"<b>Utilization:</b> {util:.1f}%<br>"
                f"<i>Simulated network link</i>"
            )
            folium.PolyLine(
                locations=[[s_node["lat"], s_node["lon"]], [d_node["lat"], d_node["lon"]]],
                color=edge_color,
                weight=5 if util >= 85.0 else 3.5,
                opacity=0.85,
                popup=folium.Popup(popup_html, max_width=260),
                tooltip=f"{s_node['label']} → {d_node['label']} ({util:.0f}%)",
            ).add_to(drain_group)

        for _, ndata in graph.nodes(data=True):
            node_color = "#fbbf24" if ndata.get("type") == "Pumping Station" else "#93c5fd"
            if ndata.get("type") == "Outfall":
                node_color = "#22c55e"
            folium.CircleMarker(
                location=[ndata["lat"], ndata["lon"]],
                radius=5,
                color=node_color,
                fill=True,
                fill_color=node_color,
                fill_opacity=0.9,
                tooltip=f"{ndata['label']} ({ndata['type']} • Demo)",
            ).add_to(drain_group)
        drain_group.add_to(m)

    if show_risk_zones and not zones_df.empty:
        zone_group = folium.FeatureGroup(name="Simulated Monitoring Zones")
        for _, row in zones_df.iterrows():
            risk_lvl = str(row.get("Risk Level", "Low"))
            color = RISK_COLORS.get(risk_lvl, "#38bdf8")
            score = float(row.get("Risk Score", 0.0))
            is_active = bool(row.get("Active Selection", False))

            # Translucent flood-exposure halo scaled to simulated risk
            folium.Circle(
                location=[row["lat"], row["lon"]],
                radius=450 + score * 9.5,
                color=color,
                weight=1.5 if not is_active else 2.5,
                fill=True,
                fill_color=color,
                fill_opacity=0.18 if not is_active else 0.28,
            ).add_to(zone_group)

            popup_html = (
                f"<div style='font-family:sans-serif;font-size:12px;min-width:200px;'>"
                f"<b>{row['Zone']}</b> ({row['Short Name']})<br>"
                f"<b>Basin:</b> {row['Basin']}<br>"
                f"<b>Sensor ID:</b> {row['Sensor ID']} <i>(Simulated)</i><br>"
                f"<hr style='margin:4px 0;'>"
                f"<b>Risk:</b> <span style='color:{color};font-weight:bold;'>{risk_lvl} ({score}/100)</span><br>"
                f"<b>Rainfall:</b> {row['Rainfall (mm/hr)']} mm/hr<br>"
                f"<b>Water Level:</b> {row['Water Level (cm)']} cm (crit: {row['Critical Threshold (cm)']} cm)<br>"
                f"<b>Drain Capacity:</b> {row['Drain Capacity (%)']}%<br>"
                f"<i>Illustrative demo coordinates only.</i>"
                f"</div>"
            )
            folium.CircleMarker(
                location=[row["lat"], row["lon"]],
                radius=11 if is_active else 8,
                color="#ffffff" if is_active else color,
                weight=2.5 if is_active else 1.5,
                fill=True,
                fill_color=color,
                fill_opacity=0.92,
                popup=folium.Popup(popup_html, max_width=280),
                tooltip=f"{row['Zone']}: {risk_lvl} ({score}/100) [Simulated]",
            ).add_to(zone_group)
        zone_group.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    return m
