import json
from pathlib import Path
import pandas as pd
from sklearn.metrics import (
    f1_score,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier, XGBRegressor

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"

FEATURE_COLS = [
    "rainfall_mm_hr",
    "duration_min",
    "elevation_m",
    "catchment_area_m2",
    "runoff_coeff_c",
    "surface_storage_area_m2",
    "is_outfall",
    "upstream_area_m2",
    "nominal_out_cap_m3s",
    "effective_out_cap_m3s",
    "eff_in_cap_m3s",
    "max_out_blockage",
    "avg_in_blockage",
    "upstream_max_blockage",
    "upstream_avg_blockage",
    "est_gross_inflow_m3s",
    "est_demand_cap_ratio",
    "est_excess_depth_cm",
]


def train_models(
    csv_path: Path = DATA_DIR / "synthetic_storms.csv",
    models_dir: Path = MODELS_DIR,
) -> None:
    models_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(csv_path)

    X = df[FEATURE_COLS]
    y_depth = df["peak_depth_cm"]
    y_inundated = df["is_inundated"]

    X_train, X_test, yd_train, yd_test, yi_train, yi_test = train_test_split(
        X, y_depth, y_inundated, test_size=0.2, random_state=42, stratify=y_inundated
    )

    # 1. Flood Depth Regressor (cm)
    reg = XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.07,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
    )
    reg.fit(X_train, yd_train)
    pred_depth = reg.predict(X_test)
    r2 = r2_score(yd_test, pred_depth)
    rmse = root_mean_squared_error(yd_test, pred_depth)

    # 2. Inundation Risk Classifier (>= 25 cm)
    clf = XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.07,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
    )
    clf.fit(X_train, yi_train)
    pred_inundated = clf.predict(X_test)
    f1 = f1_score(yi_test, pred_inundated)
    prec = precision_score(yi_test, pred_inundated)
    rec = recall_score(yi_test, pred_inundated)

    reg_path = models_dir / "drainout_xgb_depth.json"
    clf_path = models_dir / "drainout_xgb.json"
    meta_path = models_dir / "feature_columns.json"

    reg.save_model(reg_path)
    clf.save_model(clf_path)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({"features": FEATURE_COLS, "inundation_threshold_cm": 25.0}, f, indent=2)

    print("[OK] XGBoost Validation Metrics (20% Holdout Test Set):")
    print(f"     Depth Regressor  -> R2: {r2:.4f} | RMSE: {rmse:.2f} cm")
    print(f"     Flood Classifier -> F1: {f1:.4f} | Precision: {prec:.4f} | Recall: {rec:.4f}")
    print(f"     Saved -> {clf_path.name}, {reg_path.name}, {meta_path.name}")


if __name__ == "__main__":
    train_models()