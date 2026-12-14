"""Risk-based municipal alert generation and triage utilities."""

from datetime import datetime
from typing import Dict, Any, List, Optional
import pandas as pd


def create_alert(risk_label: str, risk_score: float, zone: str) -> str:
    """Create a human-readable demonstration alert message (preserves starter API)."""
    messages = {
        "Low": "Conditions appear stable in this demonstration scenario. Continue routine monitoring.",
        "Moderate": "Moderate risk scenario. Increase monitoring frequency and inspect nearby drains.",
        "High": "High risk scenario. Prioritise drain inspection and prepare local response teams.",
        "Critical": "Critical risk scenario. Immediate human verification and emergency procedures may be required.",
    }
    return f"{zone}: {risk_label.upper()} RISK (demo score {risk_score}/100). {messages.get(risk_label, 'Review conditions.')}"


SEVERITY_RANK = {"Critical": 4, "High": 3, "Moderate": 2, "Low": 1}


def evaluate_zone_alerts(
    zones_df: pd.DataFrame,
    bottlenecks_df: Optional[pd.DataFrame] = None,
    high_threshold: float = 50.0,
    critical_threshold: float = 75.0,
) -> pd.DataFrame:
    """Generate structured simulated alerts across zones and drainage bottlenecks."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    alerts: List[Dict[str, Any]] = []

    if zones_df is not None and not zones_df.empty:
        for idx, row in zones_df.iterrows():
            score = float(row.get("Risk Score", 0.0))
            water = float(row.get("Water Level (cm)", 0.0))
            crit_water = float(row.get("Critical Threshold (cm)", 120.0))
            rain = float(row.get("Rainfall (mm/hr)", 0.0))
            cap = float(row.get("Drain Capacity (%)", 100.0))

            if score >= critical_threshold or water >= crit_water:
                severity = "Critical"
                action = "Dispatch field verification crew, activate dewatering pumps, and issue ward advisory (demo)."
                dispatch = "Municipal Flood Control & NDRF Standby (Demo)"
            elif score >= high_threshold:
                severity = "High"
                action = "Inspect storm grates, clear debris, and pre-stage mobile pump units (demo)."
                dispatch = "Zone Stormwater Maintenance Unit (Demo)"
            elif score >= 25.0:
                severity = "Moderate"
                action = "Increase sensor polling cadence and verify outfall gate clearance (demo)."
                dispatch = "Ward Telemetry Desk (Demo)"
            else:
                severity = "Low"
                action = "Routine monitoring; no immediate field intervention required (demo)."
                dispatch = "Automated Watchlist (Demo)"

            triggers = []
            if rain >= 65:
                triggers.append(f"Heavy rain ({rain} mm/hr)")
            if water >= crit_water * 0.85:
                triggers.append(f"Water {water} cm vs {crit_water} cm threshold")
            if cap <= 45:
                triggers.append(f"Low drain capacity ({cap}%)")
            if not triggers:
                triggers.append(f"Composite score {score}/100")

            alerts.append({
                "Alert ID": f"SIM-ALT-Z{idx + 1:02d}",
                "Timestamp": now_str,
                "Source": row["Zone"],
                "Category": "Zone Flood Risk",
                "Severity": severity,
                "Score / Util": f"{score}/100",
                "Trigger": "; ".join(triggers),
                "Recommended Action": action,
                "Dispatch Target": dispatch,
                "Status": "Simulated Demo Alert",
                "_rank": SEVERITY_RANK[severity],
            })

    if bottlenecks_df is not None and not bottlenecks_df.empty:
        for idx, brow in bottlenecks_df.iterrows():
            util = float(brow.get("Utilization (%)", 0.0))
            severity = "Critical" if util >= 100.0 else "High"
            alerts.append({
                "Alert ID": f"SIM-ALT-N{idx + 1:02d}",
                "Timestamp": now_str,
                "Source": f"{brow['From']} → {brow['To']}",
                "Category": "Drainage Bottleneck",
                "Severity": severity,
                "Score / Util": f"{util:.1f}% util",
                "Trigger": f"Flow {brow['Flow (demo m³/s)']} / {brow['Capacity (demo m³/s)']} demo m³/s",
                "Recommended Action": "Check culvert obstruction, initiate bypass diversion, or boost downstream pump.",
                "Dispatch Target": "Drainage Engineering Cell (Demo)",
                "Status": "Simulated Demo Alert",
                "_rank": SEVERITY_RANK[severity],
            })

    if not alerts:
        return pd.DataFrame()

    df = pd.DataFrame(alerts).sort_values(["_rank", "Alert ID"], ascending=[False, True]).drop(columns=["_rank"])
    return df.reset_index(drop=True)
