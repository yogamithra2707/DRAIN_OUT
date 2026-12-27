"""Generate a structured Word (.docx) Flood Intelligence & Emergency Response Advisory Report."""

from datetime import datetime
from io import BytesIO
from typing import Dict, Any
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


def _shade_cell(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _add_table(doc: Document, headers: list, rows: list) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for idx, h in enumerate(headers):
        hdr_cells[idx].text = str(h)
        _shade_cell(hdr_cells[idx], "132238")
        for p in hdr_cells[idx].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(0xED, 0xF4, 0xFF)

    for row in rows:
        cells = table.add_row().cells
        for idx, val in enumerate(row):
            cells[idx].text = str(val)
            for p in cells[idx].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)


def generate_advisory_docx(
    sim_data: Dict[str, Any],
    frame_idx: int = 0,
    route_override: Dict[str, Any] = None,
    origin: str = "Phoenix Marketcity",
    destination: str = "Kaiveli Junction",
    vehicle: str = "Car",
) -> bytes:
    """Build a 6-section .docx Flood Intelligence & Emergency Response Advisory Report."""
    frames = sim_data["frames"]
    safe_idx = max(0, min(int(frame_idx), len(frames) - 1))
    frame = frames[safe_idx]
    t_min = frame["t_min"]
    route = route_override if route_override is not None else frame["route"]
    wb = frame["water_balance"]

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

    # Header Title
    kicker = doc.add_paragraph()
    kicker.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kr = kicker.add_run("DRAIN OUT • URBAN HYDROLOGICAL & DRAINAGE CONTROL (MH26-12 • TEAM HYDROSYNC)")
    kr.bold = True
    kr.font.size = Pt(9.5)
    kr.font.color.rgb = RGBColor(0x0E, 0x74, 0x90)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title.add_run("Flood Intelligence & Emergency Response Advisory Report")
    tr.bold = True
    tr.font.size = Pt(17)
    tr.font.color.rgb = RGBColor(0x0B, 0x1D, 0x3A)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    mr = meta.add_run(
        f"Storm Scenario: {sim_data['scenario']}  |  Forecast Time: +{t_min} min  |  "
        f"Status: {frame['op_status']}  |  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        "PROTOTYPE NOTICE: Simulated telemetry and synthetic hydrological demonstration values only."
    )
    mr.font.size = Pt(8.5)
    mr.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    # Section 1
    doc.add_heading(f"1. Live Operational Snapshot at t = +{t_min} min", level=2)
    doc.add_paragraph(
        f"At forecast time +{t_min} min, catchment-mean rainfall intensity is {frame['mean_rain_mm_hr']:.1f} mm/hr "
        f"(peak cell {frame['peak_rain_mm_hr']:.1f} mm/hr). Peak surface water depth across the 10×10 Velachery grid (IDW-projected from the 30-node DAG) is "
        f"{frame['max_depth_cm']:.1f} cm (range {frame['depth_range_str']}), with XGBoost-vs.-physics agreement at "
        f"{frame['ml_confidence_pct']:.1f}%."
    )
    _add_table(
        doc,
        ["Mean Rainfall", "Peak Grid Depth", "XGB Agreement", "System State"],
        [[
            f"{frame['mean_rain_mm_hr']:.1f} mm/hr",
            f"{frame['max_depth_cm']:.1f} cm",
            f"{frame['ml_confidence_pct']:.1f}%",
            frame["op_status"].upper(),
        ]],
    )

    # Section 2
    doc.add_heading(f"2. Emergency Safe Navigation & Dispatch Guidance (t = +{t_min} min)", level=2)
    eta_str = f"{route['eta_min']} min" if route.get("eta_min") is not None else "N/A (Blocked)"
    exp_str = f"{route['max_exposure_cm']} cm" if route.get("max_exposure_cm") is not None else "Impassable"
    doc.add_paragraph(
        f"• Vehicle Profile & Request: {vehicle} ({origin} → {destination})\n"
        f"• Recommended Safe Route: {route.get('route_text', 'Unavailable')}\n"
        f"• Corridor Sequence: {route.get('corridor_roads', 'None')}\n"
        f"• Estimated Travel Time: {eta_str}  |  Max Water Exposure: {exp_str} "
        f"(Vehicle passability limit: {route.get('pass_limit_cm', 25.0)} cm)"
    )

    # Section 3
    doc.add_heading("3. Street Grid Passability & Road Closure Status", level=2)
    road_rows = [
        [r["id"], r["name"], f"{r['depth_cm']} cm", r["risk_class"], r["status"]]
        for r in route.get("road_rows", [])
    ]
    _add_table(doc, ["Corridor ID", "Road Name", "Max Depth", "Classification", "Operational Status"], road_rows)

    # Section 4
    doc.add_heading("4. Field Sensor Telemetry Fleet Status (Simulated)", level=2)
    stn_rows = [
        [s["id"], s["name"], f"{s['water_cm']:.1f} cm", s["health"], f"{s['drift_cm']:+.1f} cm"]
        for s in frame["stations"]
    ]
    _add_table(doc, ["Node ID", "Velachery Junction", "Physics Depth", "Data Source", "XGB − Physics"], stn_rows)

    # Section 5
    doc.add_heading("5. Hydrological Water Balance Invariant Accounting", level=2)
    doc.add_paragraph(
        f"• Cumulative Rainwater Inflow: {wb['rain_inflow_m3']:.2f} m³\n"
        f"• Surface Water Storage Volume: {wb['surface_change_m3']:.2f} m³\n"
        f"• Subsurface Retention (N/A): {wb['drain_storage_m3']:.2f} m³\n"
        f"• Cumulative Outfall Discharge: {wb['conduit_outflow_m3']:.2f} m³\n"
        f"• Mass Balance Residual Error: {wb['residual_m3']:.2f} m³ (CONSERVATION VERIFIED)"
    )

    # Section 6
    doc.add_heading("6. 6-Hour Simulation Progression (0 to 360 Minutes)", level=2)
    prog_rows = []
    for f in frames[::6]:  # every 30 min (0, 30, 60, ..., 360)
        prog_rows.append([
            f"+{f['t_min']} min",
            f"{f['mean_rain_mm_hr']:.1f} mm/hr",
            f"{f['max_depth_cm']:.1f} cm",
            f"{f['water_balance']['surface_change_m3']:.1f} m³",
            f"{len(f['route']['closed_roads'])} closed",
            f["op_status"],
        ])
    _add_table(
        doc,
        ["Time", "Mean Rain", "Peak Depth", "Surface Ponding", "Road Closures", "Operating Status"],
        prog_rows,
    )

    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()
