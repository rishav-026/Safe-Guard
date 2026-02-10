import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
ART_DIR = ROOT / "ml" / "artifacts"


def load_feature_spec() -> Dict:
    spec_path = DATA_DIR / "feature_spec.json"
    with spec_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_feature_matrix(
    df: pd.DataFrame,
    spec: Dict,
    feature_columns: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, List[str]]:
    df = df.copy()
    for col, categories in spec["categories"].items():
        df[col] = pd.Categorical(df[col], categories=categories)

    numeric_cols = spec["numeric"] + spec["boolean"]
    df[numeric_cols] = df[numeric_cols].fillna(0)
    df[numeric_cols] = df[numeric_cols].astype(float)

    X_cat = pd.get_dummies(df[spec["categorical"]], prefix=spec["categorical"])
    X = pd.concat([df[numeric_cols], X_cat], axis=1)

    if feature_columns is None:
        feature_columns = X.columns.tolist()
    else:
        X = X.reindex(columns=feature_columns, fill_value=0)

    return X, feature_columns


def train_xgboost(train_df: pd.DataFrame, val_df: pd.DataFrame, spec: Dict) -> Dict:
    X_train, feature_columns = build_feature_matrix(train_df, spec)
    X_val, _ = build_feature_matrix(val_df, spec, feature_columns)
    y_train = train_df[spec["target"]]
    y_val = val_df[spec["target"]]

    pos = y_train.sum()
    neg = len(y_train) - pos
    scale_pos_weight = float(neg / max(pos, 1))

    model = XGBClassifier(
        n_estimators=220,
        max_depth=5,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        n_jobs=-1,
        random_state=42,
        scale_pos_weight=scale_pos_weight,
    )
    model.fit(X_train, y_train)

    val_pred = model.predict(X_val)
    val_prob = model.predict_proba(X_val)[:, 1]

    metrics = {
        "accuracy": float(accuracy_score(y_val, val_pred)),
        "roc_auc": float(roc_auc_score(y_val, val_prob)),
        "confusion_matrix": confusion_matrix(y_val, val_pred).tolist(),
        "class_balance": {
            "positive": int(pos),
            "negative": int(neg),
        },
    }

    return {
        "model": model,
        "feature_columns": feature_columns,
        "metrics": metrics,
    }


def train_isolation_forest(train_df: pd.DataFrame, spec: Dict) -> Dict:
    behavior_cols = [
        "amount_deviation",
        "unusual_time",
        "new_device",
        "distance_from_usual",
        "phone_activity_recent",
        "screen_sharing_detected",
        "recent_call_duration_sec",
    ]
    X_beh = train_df[behavior_cols].fillna(0).astype(float)

    pipeline = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "iso",
                IsolationForest(
                    n_estimators=200,
                    contamination=0.02,
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(X_beh)

    raw_scores = -pipeline.decision_function(X_beh)
    min_score = float(np.min(raw_scores))
    max_score = float(np.max(raw_scores))

    return {
        "pipeline": pipeline,
        "behavior_cols": behavior_cols,
        "min_score": min_score,
        "max_score": max_score,
    }


def normalize_anomaly(raw_score: float, min_score: float, max_score: float) -> float:
    if max_score - min_score <= 1e-6:
        return 0.0
    norm = (raw_score - min_score) / (max_score - min_score)
    return float(np.clip(norm, 0.0, 1.0))


def main() -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)

    spec = load_feature_spec()
    train_df = pd.read_csv(DATA_DIR / "train.csv")
    val_df = pd.read_csv(DATA_DIR / "val.csv")
    test_df = pd.read_csv(DATA_DIR / "test.csv")

    xgb_results = train_xgboost(train_df, val_df, spec)
    xgb_model = xgb_results["model"]
    feature_columns = xgb_results["feature_columns"]

    X_val, _ = build_feature_matrix(val_df, spec, feature_columns)
    test_X, _ = build_feature_matrix(test_df, spec, feature_columns)
    test_y = test_df[spec["target"]]
    test_pred = xgb_model.predict(test_X)
    test_prob = xgb_model.predict_proba(test_X)[:, 1]

    test_metrics = {
        "accuracy": float(accuracy_score(test_y, test_pred)),
        "roc_auc": float(roc_auc_score(test_y, test_prob)),
        "confusion_matrix": confusion_matrix(test_y, test_pred).tolist(),
    }

    iso_results = train_isolation_forest(train_df[train_df[spec["target"]] == 0], spec)

    # Calibration on validation split to stretch risk scores into 0-100 range
    val_beh = val_df[iso_results["behavior_cols"]].fillna(0).astype(float)
    val_raw_anomaly = -iso_results["pipeline"].decision_function(val_beh)
    val_anomaly_norm = [
        normalize_anomaly(score, iso_results["min_score"], iso_results["max_score"])
        for score in val_raw_anomaly
    ]

    val_xgb_prob = xgb_model.predict_proba(X_val)[:, 1]
    raw_combined = 0.75 * val_xgb_prob + 0.25 * np.array(val_anomaly_norm)
    p05 = float(np.quantile(raw_combined, 0.05))
    p95 = float(np.quantile(raw_combined, 0.95))
    p99 = float(np.quantile(raw_combined, 0.99))
    mean_raw = float(np.mean(raw_combined))
    std_raw = float(np.std(raw_combined))

    joblib.dump(xgb_model, ART_DIR / "xgboost_model.pkl")
    joblib.dump(iso_results["pipeline"], ART_DIR / "isolation_forest.pkl")

    with (ART_DIR / "feature_columns.json").open("w", encoding="utf-8") as f:
        json.dump(feature_columns, f, indent=2)

    with (ART_DIR / "isolation_meta.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "min_score": iso_results["min_score"],
                "max_score": iso_results["max_score"],
                "behavior_cols": iso_results["behavior_cols"],
                "version": "v1",
            },
            f,
            indent=2,
        )

    with (ART_DIR / "metrics.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "validation": xgb_results["metrics"],
                "test": test_metrics,
                "xgboost_version": "v1",
                "isolation_forest_version": "v1",
            },
            f,
            indent=2,
        )

    with (ART_DIR / "score_calibration.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "p05": p05,
                "p95": p95,
                "p99": p99,
                "mean": mean_raw,
                "std": std_raw,
                "weights": {"xgboost": 0.75, "anomaly": 0.25},
            },
            f,
            indent=2,
        )

    print("Saved model artifacts to", ART_DIR)


if __name__ == "__main__":
    main()
