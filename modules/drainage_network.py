"""NetworkX-based stormwater drainage topology, hydraulic load propagation, and bottleneck analysis."""

from typing import Dict, Any, List, Optional, Tuple
import networkx as nx
import pandas as pd
import plotly.graph_objects as go


def build_drainage_network() -> nx.DiGraph:
    """Build a small illustrative drainage graph with demo capacities and loads."""
    graph = nx.DiGraph()
    segments = [
        ("D1", "D2", 80, 45),
        ("D2", "D3", 60, 55),
        ("D3", "D4", 35, 34),
        ("D2", "D5", 70, 25),
        ("D5", "D6", 40, 38),
    ]
    for source, target, capacity, flow in segments:
        graph.add_edge(source, target, capacity=capacity, flow=flow)
    return graph


def find_bottlenecks(graph: nx.DiGraph) -> List[Dict[str, Any]]:
    """Flag demo segments where flow reaches at least 85% of stated capacity."""
    results = []
    for source, target, data in graph.edges(data=True):
        capacity = data.get("capacity", 0)
        flow = data.get("flow", 0)
        utilization = (flow / capacity) * 100.0 if capacity else 100.0
        if utilization >= 85.0:
            results.append({
                "Drain segment": f"{source} → {target}",
                "Capacity (demo units)": round(capacity, 1),
                "Estimated flow (demo units)": round(flow, 1),
                "Utilization": f"{utilization:.1f}%",
                "Status": "Potential bottleneck",
            })
    return results


# Illustrative municipal stormwater network nodes (demo positions & coordinates around Chennai)
MUNICIPAL_NODES: Dict[str, Dict[str, Any]] = {
    "C1_NorthCatch": {
        "label": "Perambur Catchment",
        "type": "Catchment",
        "lat": 13.1120,
        "lon": 80.2280,
        "x": 0.0,
        "y": 2.2,
        "base_inflow": 18.0,
        "elevation_m": 8.4,
    },
    "C2_WestCatch": {
        "label": "Anna Nagar Catchment",
        "type": "Catchment",
        "lat": 13.0890,
        "lon": 80.2150,
        "x": 0.0,
        "y": 0.8,
        "base_inflow": 22.0,
        "elevation_m": 9.1,
    },
    "C3_SouthCatch": {
        "label": "T. Nagar Catchment",
        "type": "Catchment",
        "lat": 13.0450,
        "lon": 80.2350,
        "x": 0.3,
        "y": -1.2,
        "base_inflow": 25.0,
        "elevation_m": 7.6,
    },
    "J1_Vyasarpadi": {
        "label": "Vyasarpadi Junction",
        "type": "Junction",
        "lat": 13.1060,
        "lon": 80.2520,
        "x": 1.6,
        "y": 2.0,
        "base_inflow": 6.0,
        "elevation_m": 6.2,
    },
    "J2_Egmore": {
        "label": "Egmore Culvert Hub",
        "type": "Junction",
        "lat": 13.0785,
        "lon": 80.2600,
        "x": 1.8,
        "y": 0.7,
        "base_inflow": 8.0,
        "elevation_m": 5.5,
    },
    "J3_Saidapet": {
        "label": "Saidapet Gate",
        "type": "Junction",
        "lat": 13.0230,
        "lon": 80.2290,
        "x": 1.8,
        "y": -1.2,
        "base_inflow": 9.0,
        "elevation_m": 5.0,
    },
    "P1_CentralPump": {
        "label": "Central Pump Station",
        "type": "Pumping Station",
        "lat": 13.0827,
        "lon": 80.2750,
        "x": 3.4,
        "y": 1.2,
        "base_inflow": 4.0,
        "elevation_m": 4.1,
    },
    "P2_VelacheryPump": {
        "label": "Velachery Relief Pump",
        "type": "Pumping Station",
        "lat": 12.9920,
        "lon": 80.2230,
        "x": 3.4,
        "y": -1.0,
        "base_inflow": 7.0,
        "elevation_m": 3.4,
    },
    "O1_BuckinghamOutfall": {
        "label": "Buckingham Canal Outfall",
        "type": "Outfall",
        "lat": 13.0880,
        "lon": 80.2920,
        "x": 5.0,
        "y": 1.2,
        "base_inflow": 0.0,
        "elevation_m": 1.8,
    },
    "O2_AdyarOutfall": {
        "label": "Adyar Estuary Outfall",
        "type": "Outfall",
        "lat": 13.0120,
        "lon": 80.2740,
        "x": 5.0,
        "y": -1.0,
        "base_inflow": 0.0,
        "elevation_m": 1.5,
    },
}

# (source, target, base_capacity, split_ratio, length_km)
MUNICIPAL_SEGMENTS: List[Tuple[str, str, float, float, float]] = [
    ("C1_NorthCatch", "J1_Vyasarpadi", 42.0, 1.0, 2.8),
    ("C2_WestCatch", "J2_Egmore", 45.0, 0.75, 4.9),
    ("C2_WestCatch", "J1_Vyasarpadi", 28.0, 0.25, 3.8),
    ("C3_SouthCatch", "J3_Saidapet", 48.0, 0.65, 2.5),
    ("C3_SouthCatch", "J2_Egmore", 32.0, 0.35, 4.1),
    ("J1_Vyasarpadi", "P1_CentralPump", 52.0, 1.0, 3.2),
    ("J2_Egmore", "P1_CentralPump", 64.0, 0.72, 1.9),
    ("J2_Egmore", "P2_VelacheryPump", 36.0, 0.28, 8.6),
    ("J3_Saidapet", "P2_VelacheryPump", 50.0, 1.0, 3.6),
    ("P1_CentralPump", "O1_BuckinghamOutfall", 105.0, 1.0, 2.0),
    ("P2_VelacheryPump", "O2_AdyarOutfall", 84.0, 1.0, 5.8),
]


def build_municipal_drainage_network(
    rainfall_mm_hr: float = 45.0,
    drain_capacity_percent: float = 65.0,
    blocked_edges: Optional[List[str]] = None,
    desilting_boost_pct: float = 0.0,
    pump_boost_pct: float = 0.0,
) -> nx.DiGraph:
    """Build an illustrative directed stormwater network with dynamic flow propagation."""
    blocked_set = set(blocked_edges or [])
    rain_factor = max(0.15, float(rainfall_mm_hr) / 45.0)
    cap_factor = float(max(0.15, min(1.35, (drain_capacity_percent + desilting_boost_pct) / 65.0)))

    graph = nx.DiGraph()
    for node_id, attrs in MUNICIPAL_NODES.items():
        local_inflow = round(attrs["base_inflow"] * rain_factor, 2)
        graph.add_node(node_id, **attrs, local_inflow=local_inflow, accumulated_flow=local_inflow)

    for src, dst, base_cap, split_ratio, length_km in MUNICIPAL_SEGMENTS:
        seg_id = f"{src} -> {dst}"
        eff_cap = base_cap * cap_factor
        # Pumping stations benefit from emergency pump boosts
        if MUNICIPAL_NODES[src]["type"] == "Pumping Station" and pump_boost_pct > 0:
            eff_cap *= 1.0 + (pump_boost_pct / 100.0)
        if seg_id in blocked_set:
            eff_cap *= 0.35

        graph.add_edge(
            src,
            dst,
            segment_id=seg_id,
            base_capacity=base_cap,
            capacity=round(eff_cap, 2),
            split_ratio=split_ratio,
            length_km=length_km,
            flow=0.0,
            utilization=0.0,
            blocked=(seg_id in blocked_set),
        )

    # Propagate runoff downstream in topological order
    for node_id in nx.topological_sort(graph):
        node_flow = graph.nodes[node_id]["accumulated_flow"]
        out_edges = list(graph.out_edges(node_id, data=True))
        if not out_edges:
            continue
        total_ratio = sum(d["split_ratio"] for _, _, d in out_edges) or 1.0
        for _, dst, d in out_edges:
            seg_flow = node_flow * (d["split_ratio"] / total_ratio)
            d["flow"] = round(seg_flow, 2)
            cap = d["capacity"]
            d["utilization"] = round((seg_flow / cap) * 100.0 if cap > 0 else 100.0, 1)
            graph.nodes[dst]["accumulated_flow"] = round(
                graph.nodes[dst]["accumulated_flow"] + seg_flow, 2
            )

    return graph


def analyze_municipal_network(graph: nx.DiGraph) -> Dict[str, Any]:
    """Compute NetworkX centrality, bottlenecks, and segment status tables."""
    try:
        betweenness = nx.betweenness_centrality(graph, normalized=True)
        in_deg = dict(graph.in_degree())
        out_deg = dict(graph.out_degree())

        segment_rows = []
        bottleneck_rows = []
        for src, dst, data in graph.edges(data=True):
            util = float(data.get("utilization", 0.0))
            if util >= 100.0:
                status = "Surcharged (Critical)"
            elif util >= 85.0:
                status = "Potential Bottleneck"
            elif util >= 70.0:
                status = "Elevated Load"
            else:
                status = "Normal"

            row = {
                "Segment ID": data.get("segment_id", f"{src} -> {dst}"),
                "From": graph.nodes[src]["label"],
                "To": graph.nodes[dst]["label"],
                "Capacity (demo m³/s)": round(data.get("capacity", 0.0), 1),
                "Flow (demo m³/s)": round(data.get("flow", 0.0), 1),
                "Utilization (%)": util,
                "Length (km)": data.get("length_km", 0.0),
                "Blocked Sim": "Yes" if data.get("blocked") else "No",
                "Status": status,
            }
            segment_rows.append(row)
            if util >= 85.0:
                downstream_nodes = len(nx.descendants(graph, dst)) + 1
                bottleneck_rows.append({
                    **row,
                    "Downstream Nodes Affected": downstream_nodes,
                })

        node_rows = []
        for nid, ndata in graph.nodes(data=True):
            node_rows.append({
                "Node ID": nid,
                "Location": ndata["label"],
                "Type": ndata["type"],
                "Elevation (m)": ndata["elevation_m"],
                "Local Runoff (demo m³/s)": ndata["local_inflow"],
                "Total Throughflow (demo m³/s)": ndata["accumulated_flow"],
                "Betweenness Centrality": round(betweenness.get(nid, 0.0), 3),
                "Connections (In/Out)": f"{in_deg.get(nid, 0)} / {out_deg.get(nid, 0)}",
            })

        segments_df = pd.DataFrame(segment_rows).sort_values("Utilization (%)", ascending=False)
        bottlenecks_df = (
            pd.DataFrame(bottleneck_rows).sort_values("Utilization (%)", ascending=False)
            if bottleneck_rows
            else pd.DataFrame()
        )
        nodes_df = pd.DataFrame(node_rows).sort_values("Total Throughflow (demo m³/s)", ascending=False)

        return {
            "ok": True,
            "segments_df": segments_df,
            "bottlenecks_df": bottlenecks_df,
            "nodes_df": nodes_df,
            "edge_count": graph.number_of_edges(),
            "node_count": graph.number_of_nodes(),
            "bottleneck_count": len(bottleneck_rows),
            "max_utilization": float(segments_df["Utilization (%)"].max()) if not segments_df.empty else 0.0,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "segments_df": pd.DataFrame(),
            "bottlenecks_df": pd.DataFrame(),
            "nodes_df": pd.DataFrame(),
            "edge_count": 0,
            "node_count": 0,
            "bottleneck_count": 0,
            "max_utilization": 0.0,
            "error": f"Network analysis error: {exc}",
        }


def get_downstream_impact(graph: nx.DiGraph, node_id: str) -> Dict[str, Any]:
    """Trace downstream nodes and discharge path to an outfall using NetworkX."""
    if node_id not in graph:
        return {"downstream_labels": [], "outfall_paths": []}
    desc = list(nx.descendants(graph, node_id))
    desc_labels = [graph.nodes[n]["label"] for n in desc]
    outfalls = [n for n, d in graph.nodes(data=True) if d.get("type") == "Outfall"]
    paths = []
    for outfall in outfalls:
        if outfall == node_id or nx.has_path(graph, node_id, outfall):
            path = nx.shortest_path(graph, node_id, outfall)
            paths.append(" → ".join(graph.nodes[p]["label"] for p in path))
    return {"downstream_labels": desc_labels, "outfall_paths": paths}


def plot_drainage_topology(graph: nx.DiGraph) -> go.Figure:
    """Create an interactive dark-themed Plotly topological schematic of the drainage network."""
    fig = go.Figure()

    # Draw edges color-coded by utilization
    for src, dst, data in graph.edges(data=True):
        x0, y0 = graph.nodes[src]["x"], graph.nodes[src]["y"]
        x1, y1 = graph.nodes[dst]["x"], graph.nodes[dst]["y"]
        util = float(data.get("utilization", 0.0))

        if util >= 100.0:
            color, width = "#ef4444", 5.5
        elif util >= 85.0:
            color, width = "#f97316", 4.5
        elif util >= 70.0:
            color, width = "#f59e0b", 3.5
        else:
            color, width = "#38bdf8", 2.5

        fig.add_trace(go.Scatter(
            x=[x0, x1],
            y=[y0, y1],
            mode="lines",
            line=dict(color=color, width=width),
            hoverinfo="text",
            text=(
                f"{graph.nodes[src]['label']} → {graph.nodes[dst]['label']}<br>"
                f"Flow: {data['flow']} / Cap: {data['capacity']} demo m³/s<br>"
                f"Utilization: {util:.1f}%"
            ),
            showlegend=False,
        ))

        # Midpoint label for utilization %
        xm, ym = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        fig.add_annotation(
            x=xm,
            y=ym,
            text=f"{util:.0f}%",
            showarrow=False,
            font=dict(size=10, color="#e2e8f0"),
            bgcolor="rgba(13, 23, 42, 0.85)",
            bordercolor=color,
            borderwidth=1,
            borderpad=2,
        )

    type_colors = {
        "Catchment": "#60a5fa",
        "Junction": "#a78bfa",
        "Pumping Station": "#fbbf24",
        "Outfall": "#22c55e",
    }
    type_symbols = {
        "Catchment": "circle",
        "Junction": "diamond",
        "Pumping Station": "square",
        "Outfall": "triangle-right",
    }

    for node_type, color in type_colors.items():
        subset = [(nid, d) for nid, d in graph.nodes(data=True) if d.get("type") == node_type]
        if not subset:
            continue
        fig.add_trace(go.Scatter(
            x=[d["x"] for _, d in subset],
            y=[d["y"] for _, d in subset],
            mode="markers+text",
            name=node_type,
            text=[d["label"] for _, d in subset],
            textposition="top center",
            textfont=dict(size=11, color="#edf4ff"),
            marker=dict(
                size=18,
                color=color,
                symbol=type_symbols[node_type],
                line=dict(width=1.5, color="#070e1b"),
            ),
            hoverinfo="text",
            hovertext=[
                f"<b>{d['label']}</b> ({node_type})<br>"
                f"Elevation: {d['elevation_m']} m<br>"
                f"Throughflow: {d['accumulated_flow']} demo m³/s"
                for _, d in subset
            ],
        ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(13,23,42,0.45)",
        margin=dict(l=15, r=15, t=25, b=15),
        height=430,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-0.6, 5.6]),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-1.9, 2.9]),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
    )
    return fig
