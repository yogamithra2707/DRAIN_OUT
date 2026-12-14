import random
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from generate_dataset import extract_feature_rows
from physics_engine import classify_risk, simulate_storm
from predict import DrainOutPredictor

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"


def run_unseen_storm_benchmark(
    predictor: DrainOutPredictor,
    n_unseen_storms: int = 200,
    seed: int = 999,
) -> pd.DataFrame:
    """
    Generate completely unseen storm + blockage scenarios (different seed from training)
    and compare XGBoost predictions against the physics simulator ground truth.
    """
    rng = random.Random(seed)
    G = predictor.graph
    all_edge_ids = [d["edge_id"] for _, _, d in G.edges(data=True)]

    records = []
    for storm_id in range(1, n_unseen_storms + 1):
        rainfall = rng.uniform(10.0, 140.0)
        duration = rng.choice([30, 45, 60, 90, 120])
        num_blocked = rng.randint(0, 8)
        blocked_edges = rng.sample(all_edge_ids, k=num_blocked)
        blockages = {eid: round(rng.uniform(0.25, 0.95), 2) for eid in blocked_edges}

        sim = simulate_storm(G, rainfall_mm_hr=rainfall, duration_min=duration, edge_blockages=blockages)
        rows = extract_feature_rows(G, predictor.static_feats, rainfall, duration, blockages, sim)
        for r in rows:
            r["storm_id"] = storm_id
            records.append(r)

    df = pd.DataFrame(records)
    X = df[predictor.feature_cols]

    df["pred_depth_cm"] = np.clip(predictor.depth_model.predict(X), 0.0, None)
    df["pred_prob"] = predictor.risk_model.predict_proba(X)[:, 1]
    df["pred_inundated"] = (df["pred_prob"] >= 0.5).astype(int)
    df["true_risk"] = df["peak_depth_cm"].apply(classify_risk)
    df["pred_risk"] = df["pred_depth_cm"].apply(classify_risk)
    df["abs_error_cm"] = (df["pred_depth_cm"] - df["peak_depth_cm"]).abs()

    # 1. Regression Metrics (Depth in cm)
    r2_nse = r2_score(df["peak_depth_cm"], df["pred_depth_cm"])
    rmse_all = root_mean_squared_error(df["peak_depth_cm"], df["pred_depth_cm"])
    mae_all = mean_absolute_error(df["peak_depth_cm"], df["pred_depth_cm"])

    # Wet-only error (excludes trivially dry 0 cm nodes)
    wet_df = df[df["peak_depth_cm"] > 0.0]
    rmse_wet = root_mean_squared_error(wet_df["peak_depth_cm"], wet_df["pred_depth_cm"])
    mae_wet = mean_absolute_error(wet_df["peak_depth_cm"], wet_df["pred_depth_cm"])

    # 2. Classification Metrics (Inundation >= 25 cm)
    y_true = df["is_inundated"]
    y_pred = df["pred_inundated"]
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()

    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    csi = tp / max(1, tp + fp + fn)  # Critical Success Index (standard flood metric)
    roc_auc = roc_auc_score(y_true, df["pred_prob"])
    risk_band_acc = (df["true_risk"] == df["pred_risk"]).mean()

    print("=" * 68)
    print(f"1. UNSEEN STORM GENERALIZATION TEST ({n_unseen_storms} storms | {len(df):,} node checks)")
    print("=" * 68)
    print(f"  Depth Regressor (All Nodes)  -> R2 / NSE: {r2_nse:.4f} | RMSE: {rmse_all:.2f} cm | MAE: {mae_all:.2f} cm")
    print(f"  Depth Regressor (Wet Only)   -> Wet Nodes: {len(wet_df):,} | RMSE: {rmse_wet:.2f} cm | MAE: {mae_wet:.2f} cm")
    print(f"  Flood Classifier (>= 25 cm)  -> Accuracy: {acc*100:.2f}% | F1: {f1:.4f} | CSI: {csi:.4f} | ROC-AUC: {roc_auc:.4f}")
    print(f"                                  Precision: {prec:.4f} | Recall: {rec:.4f}")
    print(f"  3-Class Risk Match (L/M/H)   -> {risk_band_acc*100:.2f}%")
    print("\n  Confusion Matrix (>= 25 cm Inundation):")
    print(f"    True Safe  (TN): {tn:5d}   |   False Alarms (FP): {fp:5d}")
    print(f"    Missed Flood(FN): {fn:5d}  |   Caught Flood (TP): {tp:5d}")

    return df


def run_named_stress_tests(predictor: DrainOutPredictor) -> None:
    """Compare Physics Truth vs. XGBoost on 4 realistic Velachery scenarios."""
    scenarios = [
        ("A. Light Monsoon (Clean)", 25.0, 60, {}),
        ("B. Moderate Rain + Vijayanagar Blockage", 55.0, 60, {"VEL_E14": 0.85}),
        ("C. IMD Very Heavy + 2 Arterial Blockages", 95.0, 90, {"VEL_E14": 0.75, "VEL_E30": 0.75}),
        ("D. Extreme Cloudburst + 4 Blockages", 130.0, 120, {"VEL_E07": 0.80, "VEL_E14": 0.85, "VEL_E22": 0.80, "VEL_E30": 0.85}),
    ]

    print("\n" + "=" * 68)
    print("2. REAL-WORLD VELACHERY STRESS SCENARIOS (Physics vs. XGBoost)")
    print("=" * 68)
    for title, rain, dur, blockages in scenarios:
        phys = simulate_storm(predictor.graph, rainfall_mm_hr=rain, duration_min=dur, edge_blockages=blockages)
        ml = predictor.predict_network(rainfall_mm_hr=rain, duration_min=dur, edge_blockages=blockages)

        phys_high = {nid for nid, r in phys["nodes"].items() if r["is_inundated"]}
        ml_high = {n["node_id"] for n in ml["nodes"] if n["inundation_probability"] >= 0.5}

        diffs = [
            abs(n["predicted_depth_cm"] - phys["nodes"][n["node_id"]]["peak_depth_cm"])
            for n in ml["nodes"]
        ]
        mae_s = float(np.mean(diffs))
        max_err = float(np.max(diffs))

        print(f"  {title} ({rain:.0f} mm/hr, {dur} min)")
        print(f"    Flooded Nodes -> Physics: {len(phys_high):2d}/30 | XGBoost: {len(ml_high):2d}/30 | Exact Overlap: {len(phys_high & ml_high)}/{len(phys_high | ml_high) or 1}")
        print(f"    Depth Error   -> MAE: {mae_s:.2f} cm | Worst Node Error: {max_err:.2f} cm")


def show_worst_errors(df: pd.DataFrame, top_k: int = 5) -> None:
    """Surface the largest prediction misses so you can diagnose model weak spots."""
    print("\n" + "=" * 68)
    print(f"3. TOP {top_k} LARGEST DEPTH PREDICTION MISSES (Error Audit)")
    print("=" * 68)
    worst = df.nlargest(top_k, "abs_error_cm")
    for _, row in worst.iterrows():
        print(
            f"  Storm #{int(row['storm_id']):3d} | {row['node_id']} | "
            f"Rain={row['rainfall_mm_hr']:5.1f} mm/hr ({int(row['duration_min']):3d}m) | "
            f"OutBlk={row['max_out_blockage']:.2f} | "
            f"Physics={row['peak_depth_cm']:6.1f} cm vs XGB={row['pred_depth_cm']:6.1f} cm "
            f"(Err={row['abs_error_cm']:.1f} cm)"
        )


if __name__ == "__main__":
    predictor = DrainOutPredictor(DATA_DIR, MODELS_DIR)
    eval_df = run_unseen_storm_benchmark(predictor, n_unseen_storms=200, seed=999)
    run_named_stress_tests(predictor)
    show_worst_errors(eval_df, top_k=5)