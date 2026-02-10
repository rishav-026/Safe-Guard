import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

REGIONS = ["BLR", "MUM", "DEL", "HYD", "CHE", "PUN", "KOL", "AMD"]
MERCHANT_CATEGORIES = ["UPI_P2P", "UPI_MERCHANT", "BILL_PAY", "WALLET_TOPUP", "ECOM"]
PHONE_TYPES = ["none", "otp_request", "kyc_call", "unknown_call"]
SMS_KEYWORDS = ["none", "kyc", "otp", "bank", "upi", "loan"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare GuardianShield synthetic dataset")
    parser.add_argument("--raw", default="data/raw/creditcard.csv", help="Path to creditcard.csv")
    parser.add_argument("--out", default="data/processed", help="Output directory")
    parser.add_argument("--n-users", type=int, default=5000, help="Number of synthetic users")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--start-date", default="2025-10-01", help="Base start date")
    parser.add_argument("--download", action="store_true", help="Attempt to download via kaggle CLI")
    return parser.parse_args()


def try_download(raw_path: Path) -> None:
    if raw_path.exists():
        return
    if not shutil.which("kaggle"):
        return
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    os.system(
        "kaggle datasets download -d mlg-ulb/creditcardfraud -p data/raw --force"
    )
    zip_path = raw_path.parent / "creditcardfraud.zip"
    if zip_path.exists():
        os.system(f"python -m zipfile -e {zip_path} {raw_path.parent}")


def build_user_distribution(n_users: int, rng: np.random.Generator) -> np.ndarray:
    weights = rng.zipf(a=1.6, size=n_users).astype(float)
    return weights / weights.sum()


def pick_device(user: str, user_devices: Dict[str, List[str]], rng: np.random.Generator) -> str:
    devices = user_devices[user]
    if len(devices) == 1:
        return devices[0]
    if rng.random() < 0.8:
        return devices[0]
    return rng.choice(devices[1:])


def pick_region(user_region: str, rng: np.random.Generator) -> str:
    if rng.random() < 0.85:
        return user_region
    return rng.choice([r for r in REGIONS if r != user_region])


def choose_merchant(class_label: int, rng: np.random.Generator) -> str:
    if class_label == 1:
        return rng.choice(MERCHANT_CATEGORIES, p=[0.55, 0.15, 0.1, 0.1, 0.1])
    return rng.choice(MERCHANT_CATEGORIES, p=[0.45, 0.25, 0.15, 0.1, 0.05])


def choose_phone_activity(class_label: int, hour: int, rng: np.random.Generator) -> str:
    if class_label == 1:
        if 0 <= hour <= 5 and rng.random() < 0.7:
            return rng.choice(["kyc_call", "unknown_call", "otp_request"], p=[0.6, 0.25, 0.15])
        if rng.random() < 0.6:
            return rng.choice(["kyc_call", "unknown_call", "otp_request"], p=[0.5, 0.3, 0.2])
        return "none"
    if rng.random() < 0.1:
        return rng.choice(["otp_request", "unknown_call", "kyc_call"], p=[0.7, 0.2, 0.1])
    return "none"


def choose_sms_keyword(class_label: int, rng: np.random.Generator) -> str:
    if class_label == 1:
        return rng.choice(SMS_KEYWORDS, p=[0.1, 0.35, 0.25, 0.18, 0.07, 0.05])
    return rng.choice(SMS_KEYWORDS, p=[0.88, 0.02, 0.05, 0.03, 0.01, 0.01])


def main() -> None:
    args = parse_args()
    raw_path = Path(args.raw)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.download:
        try_download(raw_path)

    if not raw_path.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at {raw_path}. Place creditcard.csv there or run with --download."
        )

    rng = np.random.default_rng(args.seed)
    df = pd.read_csv(raw_path)

    n_users = args.n_users
    user_ids = [f"u{idx:05d}" for idx in range(n_users)]
    user_probs = build_user_distribution(n_users, rng)
    df["user_id"] = rng.choice(user_ids, size=len(df), p=user_probs)

    base = pd.Timestamp(args.start_date)
    df["timestamp"] = base + pd.to_timedelta(df["Time"], unit="s")
    day_offsets = {user: int(rng.integers(0, 45)) for user in user_ids}
    df["user_day_offset"] = df["user_id"].map(day_offsets)
    df["timestamp"] = df["timestamp"] + pd.to_timedelta(df["user_day_offset"], unit="D")
    df["timestamp"] = df["timestamp"] + pd.to_timedelta(rng.integers(-1800, 1800, size=len(df)), unit="s")

    df["hour"] = df["timestamp"].dt.hour
    df["day_of_week"] = df["timestamp"].dt.dayofweek

    device_counts = rng.integers(1, 4, size=n_users)
    user_devices = {
        user_ids[i]: [f"dev_{user_ids[i]}_{d}" for d in range(device_counts[i])]
        for i in range(n_users)
    }
    primary_device = {user: devices[0] for user, devices in user_devices.items()}

    df["device_id"] = df["user_id"].map(lambda u: pick_device(u, user_devices, rng))
    df["new_device"] = (df["device_id"] != df["user_id"].map(primary_device)).astype(int)

    user_region = {user: rng.choice(REGIONS) for user in user_ids}
    df["location_region"] = df["user_id"].map(lambda u: pick_region(user_region[u], rng))
    df["distance_from_usual"] = np.where(
        df["location_region"] == df["user_id"].map(user_region),
        0,
        rng.integers(150, 2000, size=len(df)),
    )

    df["merchant_category"] = df["Class"].map(lambda c: choose_merchant(int(c), rng))
    df["phone_activity_type"] = [
        choose_phone_activity(int(row.Class), int(row.hour), rng)
        for row in df.itertuples(index=False)
    ]
    df["phone_activity_recent"] = (df["phone_activity_type"] != "none").astype(int)
    df["sms_keyword_flag"] = df["Class"].map(lambda c: choose_sms_keyword(int(c), rng))

    screen_share_prob = np.where(df["Class"] == 1, 0.35, 0.03)
    df["screen_sharing_detected"] = (rng.random(size=len(df)) < screen_share_prob).astype(int)
    df["recent_call_duration_sec"] = 0
    mask_calls = df["phone_activity_type"] != "none"
    fraud_calls = mask_calls & (df["Class"] == 1)
    legit_calls = mask_calls & (df["Class"] == 0)
    df.loc[fraud_calls, "recent_call_duration_sec"] = rng.integers(120, 600, size=fraud_calls.sum())
    df.loc[legit_calls, "recent_call_duration_sec"] = rng.integers(10, 180, size=legit_calls.sum())

    # VoiceShield simulated signals
    df["voice_risk_score"] = np.where(
        df["Class"] == 1,
        rng.integers(60, 100, size=len(df)),
        rng.integers(0, 40, size=len(df)),
    ).astype(float)
    df["deepfake_risk_score"] = np.where(
        df["Class"] == 1,
        rng.integers(20, 80, size=len(df)),
        rng.integers(0, 20, size=len(df)),
    ).astype(float)
    df["is_scam_call"] = np.where(
        df["Class"] == 1,
        (rng.random(size=len(df)) < 0.6).astype(int),
        (rng.random(size=len(df)) < 0.05).astype(int),
    )

    df["hour_bucket"] = np.where(df["hour"].between(6, 22), "day", "night")

    baseline_amounts = (
        df[df["Class"] == 0]
        .groupby("user_id")["Amount"]
        .agg(["mean", "std"])
        .rename(columns={"mean": "baseline_avg_amount", "std": "baseline_std_amount"})
    )
    baseline_hours = (
        df.groupby("user_id")["hour_bucket"]
        .agg(lambda x: x.value_counts().idxmax())
        .rename("baseline_usual_hours")
    )
    baseline_regions = (
        df.groupby("user_id")["location_region"]
        .agg(lambda x: x.value_counts().idxmax())
        .rename("baseline_usual_regions")
    )

    baselines = pd.concat([baseline_amounts, baseline_hours, baseline_regions], axis=1)
    baselines["baseline_std_amount"] = baselines["baseline_std_amount"].fillna(0)
    global_avg = df["Amount"].mean()
    global_std = df["Amount"].std()
    baselines["baseline_avg_amount"] = baselines["baseline_avg_amount"].fillna(global_avg)
    baselines["baseline_std_amount"] = baselines["baseline_std_amount"].replace(0, global_std).fillna(global_std)

    df = df.merge(baselines, on="user_id", how="left")

    df["amount_deviation"] = (
        (df["Amount"] - df["baseline_avg_amount"]) / df["baseline_std_amount"]
    )
    df["unusual_time"] = (df["hour_bucket"] != df["baseline_usual_hours"]).astype(int)

    df = df.rename(columns={"Amount": "amount", "Class": "label"})

    baselines_out = baselines.reset_index()
    baselines_out["primary_device"] = baselines_out["user_id"].map(primary_device)
    baselines_out.to_csv(out_dir / "user_baselines.csv", index=False)

    feature_spec = {
        "numeric": [
            "amount",
            "amount_deviation",
            "baseline_avg_amount",
            "baseline_std_amount",
            "distance_from_usual",
            "hour",
            "day_of_week",
            "recent_call_duration_sec",
            "voice_risk_score",
            "deepfake_risk_score",
        ],
        "boolean": [
            "new_device",
            "unusual_time",
            "phone_activity_recent",
            "screen_sharing_detected",
            "is_scam_call",
        ],
        "categorical": [
            "merchant_category",
            "location_region",
            "phone_activity_type",
            "baseline_usual_hours",
            "sms_keyword_flag",
        ],
        "target": "label",
        "id_cols": ["user_id", "timestamp", "device_id"],
    }
    feature_spec["categories"] = {
        "merchant_category": sorted(df["merchant_category"].unique().tolist()),
        "location_region": sorted(df["location_region"].unique().tolist()),
        "phone_activity_type": sorted(df["phone_activity_type"].unique().tolist()),
        "baseline_usual_hours": sorted(df["baseline_usual_hours"].unique().tolist()),
        "sms_keyword_flag": sorted(df["sms_keyword_flag"].unique().tolist()),
    }

    with (out_dir / "feature_spec.json").open("w", encoding="utf-8") as f:
        json.dump(feature_spec, f, indent=2)

    df.to_csv(out_dir / "transactions_enriched.csv", index=False)

    from sklearn.model_selection import train_test_split

    train_df, temp_df = train_test_split(
        df, test_size=0.3, random_state=args.seed, stratify=df["label"]
    )
    val_df, test_df = train_test_split(
        temp_df, test_size=0.5, random_state=args.seed, stratify=temp_df["label"]
    )

    train_df.to_csv(out_dir / "train.csv", index=False)
    val_df.to_csv(out_dir / "val.csv", index=False)
    test_df.to_csv(out_dir / "test.csv", index=False)

    print(f"Saved processed data to {out_dir}")


if __name__ == "__main__":
    main()
