import xgboost as xgb
import json
import time
from pathlib import Path
from typing import Dict, Optional
import pandas as pd
from xgboost import XGBClassifier, XGBRegressor
from generate_dataset import compute_node_static_features, extract_feature_rows
from physics_engine import classify_risk, load_drainage_graph

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"


class DrainOutPredictor:
    """Loads exported XGBoost models and runs real-time Velachery flood forecasts."""

    def __init__(self, data_dir: Path = DATA_DIR, models_dir: Path = MODELS_DIR) -> None:
        self.graph = load_drainage_graph(data_dir)
        self.static_feats = compute_node_static_features(self.graph)

        with open(models_dir / "feature_columns.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        self.feature_cols = meta["features"]

        self.depth_model = XGBRegressor()
        self.depth_model.load_model(models_dir / "drainout_xgb_depth.json")

        self.risk_model = XGBClassifier()
        self.risk_model.load_model(models_dir / "drainout_xgb.json")

    def predict_network(
        self,
        rainfall_mm_hr: float,
        duration_min: int = 60,
        edge_blockages: Optional[Dict[str, float]] = None,
    ) -> Dict:
        t0 = time.perf_counter()
        rows = extract_feature_rows(
            self.graph,
            self.static_feats,
            rainfall_mm_hr=rainfall_mm_hr,
            duration_min=duration_min,
            edge_blockages=edge_blockages or {},
        )
        df = pd.DataFrame(rows)
        X = df[self.feature_cols]

        pred_depths = self.depth_model.predict(X)
        pred_probs = self.risk_model.predict_proba(X)[:, 1]
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        predictions = []
        for nid, depth, prob in zip(df["node_id"], pred_depths, pred_probs):
            d_cm = round(max(0.0, float(depth)), 2)
            p_flood = round(float(prob), 4)
            predictions.append({
                "node_id": nid,
                "name": self.graph.nodes[nid]["name"],
                "predicted_depth_cm": d_cm,
                "inundation_probability": p_flood,
                "risk_level": classify_risk(d_cm),
            })

        high_risk = [p for p in predictions if p["risk_level"] == "HIGH"]
        return {
            "rainfall_mm_hr": rainfall_mm_hr,
            "duration_min": duration_min,
            "inference_latency_ms": latency_ms,
            "high_risk_count": len(high_risk),
            "nodes": predictions,
        }
    def explain_node(
        self,
        node_id: str,
        rainfall_mm_hr: float = 55.0,
        duration_min: int = 60,
        edge_blockages: dict | None = None,
    ) -> dict:
        """Compute exact TreeSHAP flood-depth contributions (in cm) for a Velachery node."""
        from generate_dataset import extract_feature_rows

        rows = extract_feature_rows(
            self.graph,
            self.static_feats,
            rainfall_mm_hr,
            duration_min,
            edge_blockages or {},
        )
        df = pd.DataFrame(rows)
        row_df = df[df["node_id"] == node_id]
        if row_df.empty:
            raise ValueError(f"Unknown Velachery node_id: {node_id}")

        X_node = row_df[self.feature_cols]
        dmat = xgb.DMatrix(X_node, feature_names=self.feature_cols)
        contribs = self.depth_model.get_booster().predict(dmat, pred_contribs=True)[0]

        shap_by_feature = {
            feat: float(val) for feat, val in zip(self.feature_cols, contribs[:-1])
        }
        base_depth_cm = float(contribs[-1])
        pred_depth_cm = max(0.0, base_depth_cm + sum(shap_by_feature.values()))

        driver_groups = {
            "Rainfall & Storm": [
                "rainfall_mm_hr", "duration_min", "est_gross_inflow_m3s"
            ],
            "Drain Capacity & Blockage": [
                "nominal_out_cap_m3s", "effective_out_cap_m3s", "eff_in_cap_m3s",
                "max_out_blockage", "est_demand_cap_ratio", "est_excess_depth_cm",
            ],
            "Upstream Spillover": [
                "upstream_area_m2", "avg_in_blockage",
                "upstream_max_blockage", "upstream_avg_blockage",
            ],
            "Terrain & Catchment": [
                "elevation_m", "catchment_area_m2", "runoff_coeff_c",
                "surface_storage_area_m2", "is_outfall",
            ],
        }

        grouped_cm = {
            group: round(sum(shap_by_feature.get(f, 0.0) for f in feats), 2)
            for group, feats in driver_groups.items()
        }

        risk_level = (
            "HIGH" if pred_depth_cm >= 25.0
            else "MEDIUM" if pred_depth_cm >= 10.0
            else "LOW"
        )

        return {
            "node_id": node_id,
            "name": self.graph.nodes[node_id].get("name", node_id),
            "risk_level": risk_level,
            "base_depth_cm": round(base_depth_cm, 2),
            "predicted_depth_cm": round(pred_depth_cm, 2),
            "grouped_contributions_cm": grouped_cm,
            "feature_shap_cm": {
                k: round(v, 2)
                for k, v in sorted(shap_by_feature.items(), key=lambda x: abs(x[1]), reverse=True)
            },
        }

if __name__ == "__main__":
    predictor = DrainOutPredictor()
    out = predictor.predict_network(
        rainfall_mm_hr=55.0,
        duration_min=60,
        edge_blockages={"VEL_E14": 0.85, "VEL_E20": 0.85},
    )
    print(
        f"[OK] XGBoost 30-Node Inference completed in {out['inference_latency_ms']} ms "
        f"| HIGH risk nodes: {out['high_risk_count']}/30"
    )
    for n in out["nodes"]:
        if n["predicted_depth_cm"] >= 10.0 or n["inundation_probability"] >= 0.25:
            print(
                f"     {n['node_id']} ({n['name']}): "
                f"{n['predicted_depth_cm']} cm | "
                f"P(inundated)={n['inundation_probability']*100:.1f}% | {n['risk_level']}"
            )