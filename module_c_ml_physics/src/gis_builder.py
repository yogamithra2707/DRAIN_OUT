import json
import math
from pathlib import Path
import networkx as nx

# 30-node Velachery pilot network sloping from Guindy (~13.8 m)
# down to Velachery Lake and Pallikaranai Marsh outfalls (~4.4 m)
VELACHERY_NODES = [
    # (node_id, name, lat, lon, elev_m, area_m2, C, storage_area_m2, is_outfall, source)
    ("VEL_N01", "Guindy Race Course Rd South", 12.9945, 80.2145, 13.8, 32000, 0.85, 2200, False, "drain_map"),
    ("VEL_N02", "Phoenix Marketcity Entrance", 12.9912, 80.2168, 12.9, 38000, 0.90, 2600, False, "drain_map"),
    ("VEL_N03", "Velachery Main Rd - Guru Nanak", 12.9930, 80.2215, 12.6, 34000, 0.84, 2400, False, "drain_map"),
    ("VEL_N04", "Five Furlong Rd Junction", 12.9895, 80.2125, 12.4, 30000, 0.82, 2100, False, "terrain_fallback"),
    ("VEL_N05", "Checkpost / Velachery Bypass N", 12.9882, 80.2185, 11.8, 40000, 0.88, 2800, False, "drain_map"),
    ("VEL_N06", "Dhandeeswaram Nagar North", 12.9875, 80.2248, 11.2, 31000, 0.80, 2300, False, "drain_map"),
    ("VEL_N07", "Taramani Link Rd West", 12.9860, 80.2295, 10.6, 35000, 0.83, 2500, False, "drain_map"),
    ("VEL_N08", "100ft Bypass Rd - North", 12.9852, 80.2152, 11.0, 36000, 0.86, 2400, False, "drain_map"),
    ("VEL_N09", "Vijayanagar Bus Stand", 12.9815, 80.2182, 9.6, 45000, 0.92, 3000, False, "drain_map"),
    ("VEL_N10", "Velachery Main Rd - Central", 12.9822, 80.2228, 9.8, 37000, 0.87, 2500, False, "drain_map"),
    ("VEL_N11", "Baby Nagar Main Rd", 12.9818, 80.2278, 9.2, 33000, 0.81, 2200, False, "terrain_fallback"),
    ("VEL_N12", "Taramani Link Rd - TCS", 12.9805, 80.2332, 8.9, 42000, 0.88, 2700, False, "drain_map"),
    ("VEL_N13", "100ft Bypass Rd - Central", 12.9790, 80.2145, 9.4, 38000, 0.86, 2500, False, "drain_map"),
    ("VEL_N14", "VGP Selva Nagar", 12.9778, 80.2195, 8.5, 36000, 0.85, 2400, False, "drain_map"),
    ("VEL_N15", "AGS Colony North", 12.9782, 80.2245, 8.4, 34000, 0.82, 2300, False, "terrain_fallback"),
    ("VEL_N16", "Periyar Nagar Velachery", 12.9765, 80.2292, 7.9, 32000, 0.80, 2200, False, "drain_map"),
    ("VEL_N17", "Velachery MRTS Station Rd", 12.9752, 80.2335, 7.6, 41000, 0.87, 2800, False, "drain_map"),
    ("VEL_N18", "100ft Bypass Rd - South", 12.9742, 80.2155, 8.0, 39000, 0.88, 2600, False, "drain_map"),
    ("VEL_N19", "Ram Nagar North", 12.9730, 80.2115, 7.8, 35000, 0.81, 2400, False, "terrain_fallback"),
    ("VEL_N20", "Kaiveli Junction", 12.9722, 80.2192, 7.1, 44000, 0.90, 2900, False, "drain_map"),
    ("VEL_N21", "AGS Colony South", 12.9728, 80.2248, 7.2, 33000, 0.83, 2200, False, "drain_map"),
    ("VEL_N22", "Bharathi Nagar", 12.9715, 80.2298, 6.8, 31000, 0.80, 2100, False, "terrain_fallback"),
    ("VEL_N23", "Velachery Lake North Bund", 12.9702, 80.2145, 6.4, 28000, 0.72, 2600, False, "drain_map"),
    ("VEL_N24", "Ram Nagar South (Low Pocket)", 12.9685, 80.2118, 6.1, 36000, 0.84, 2300, False, "terrain_fallback"),
    ("VEL_N25", "Velachery Main Rd - Pallikaranai Entry", 12.9675, 80.2198, 6.0, 42000, 0.89, 2800, False, "drain_map"),
    ("VEL_N26", "Kamakoti Nagar East", 12.9678, 80.2255, 5.9, 35000, 0.82, 2300, False, "drain_map"),
    ("VEL_N27", "MRTS South Feeder Canal", 12.9672, 80.2315, 5.8, 34000, 0.78, 2500, False, "drain_map"),
    ("VEL_N28", "Velachery Lake Outfall", 12.9660, 80.2142, 4.8, 20000, 0.65, 5000, True, "drain_map"),
    ("VEL_N29", "Pallikaranai Marsh Outfall W", 12.9625, 80.2205, 4.5, 22000, 0.65, 6000, True, "drain_map"),
    ("VEL_N30", "Pallikaranai Marsh Outfall E", 12.9628, 80.2295, 4.4, 22000, 0.65, 6000, True, "drain_map"),
]

VELACHERY_EDGES = [
    ("VEL_N01", "VEL_N02", 0.70), ("VEL_N01", "VEL_N04", 0.65),
    ("VEL_N02", "VEL_N05", 0.85), ("VEL_N03", "VEL_N05", 0.75),
    ("VEL_N03", "VEL_N06", 0.75), ("VEL_N04", "VEL_N08", 0.75),
    ("VEL_N05", "VEL_N09", 1.00), ("VEL_N06", "VEL_N10", 0.85),
    ("VEL_N06", "VEL_N07", 0.75), ("VEL_N07", "VEL_N11", 0.85),
    ("VEL_N07", "VEL_N12", 0.85), ("VEL_N08", "VEL_N09", 0.85),
    ("VEL_N08", "VEL_N13", 0.90), ("VEL_N09", "VEL_N14", 1.15),
    ("VEL_N10", "VEL_N14", 0.95), ("VEL_N10", "VEL_N15", 0.85),
    ("VEL_N11", "VEL_N15", 0.80), ("VEL_N11", "VEL_N16", 0.85),
    ("VEL_N12", "VEL_N17", 0.95), ("VEL_N13", "VEL_N18", 0.95),
    ("VEL_N13", "VEL_N19", 0.75), ("VEL_N14", "VEL_N20", 1.20),
    ("VEL_N15", "VEL_N21", 0.95), ("VEL_N16", "VEL_N22", 0.95),
    ("VEL_N17", "VEL_N22", 1.00), ("VEL_N17", "VEL_N27", 1.05),
    ("VEL_N18", "VEL_N20", 1.00), ("VEL_N18", "VEL_N23", 0.95),
    ("VEL_N19", "VEL_N24", 0.80), ("VEL_N20", "VEL_N25", 1.35),
    ("VEL_N21", "VEL_N25", 1.00), ("VEL_N21", "VEL_N26", 0.95),
    ("VEL_N22", "VEL_N26", 0.95), ("VEL_N22", "VEL_N27", 1.00),
    ("VEL_N23", "VEL_N28", 1.15), ("VEL_N24", "VEL_N28", 0.95),
    ("VEL_N25", "VEL_N29", 1.50), ("VEL_N26", "VEL_N29", 1.25),
    ("VEL_N27", "VEL_N30", 1.35),
]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def manning_full_flow_m3s(diameter_m: float, slope: float, manning_n: float = 0.015) -> float:
    area = math.pi * (diameter_m ** 2) / 4.0
    rh = diameter_m / 4.0
    return (1.0 / manning_n) * area * (rh ** (2.0 / 3.0)) * (slope ** 0.5)


def build_velachery_graph(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    G = nx.DiGraph()
    node_lookup, node_features, edge_features = {}, [], []

    for nid, name, lat, lon, elev, area, c_val, storage_area, is_outfall, src in VELACHERY_NODES:
        props = {
            "node_id": nid,
            "name": name,
            "elevation_m": elev,
            "catchment_area_m2": area,
            "runoff_coeff_c": c_val,
            "surface_storage_area_m2": storage_area * 3,
            "is_outfall": is_outfall,
            "data_source": src,
        }
        node_lookup[nid] = (lat, lon, elev)
        G.add_node(nid, **props)
        node_features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": props,
        })

    for idx, (u, v, diam) in enumerate(VELACHERY_EDGES, start=1):
        diam = round(diam * 1.35, 2)
        lat1, lon1, z1 = node_lookup[u]
        lat2, lon2, z2 = node_lookup[v]
        length_m = round(haversine_m(lat1, lon1, lat2, lon2), 1)
        slope = round(max((z1 - z2) / max(length_m, 1.0), 0.001), 5)
        q_max = round(manning_full_flow_m3s(diam, slope, 0.015), 3)

        edge_props = {
            "edge_id": f"VEL_E{idx:02d}",
            "from_node_id": u,
            "to_node_id": v,
            "length_m": length_m,
            "slope": slope,
            "diameter_m": diam,
            "manning_n": 0.015,
            "max_flow_capacity_m3s": q_max,
            "blockage_factor": 0.0,
        }
        G.add_edge(u, v, **edge_props)
        edge_features.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[lon1, lat1], [lon2, lat2]]},
            "properties": edge_props,
        })

    assert nx.is_directed_acyclic_graph(G), "Drainage graph contains a cycle!"
    dangling = [n for n, d in G.nodes(data=True) if not d["is_outfall"] and G.out_degree(n) == 0]
    assert not dangling, f"Non-outfall nodes have no downstream drain: {dangling}"

    with open(output_dir / "velachery_nodes.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": node_features}, f, indent=2)
    with open(output_dir / "velachery_edges.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": edge_features}, f, indent=2)

    print(f"[OK] Built Velachery Drainage DAG: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    print(f"     Terrain-fallback nodes: {sum(1 for _, d in G.nodes(data=True) if d['data_source'] == 'terrain_fallback')}")


if __name__ == "__main__":
    build_velachery_graph(Path(__file__).resolve().parent.parent / "data")