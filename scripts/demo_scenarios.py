from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.risk_engine import score_transaction


BASELINE = {
    "baseline_avg_amount": 1800,
    "baseline_std_amount": 500,
    "baseline_usual_hours": "day",
    "baseline_usual_regions": "BLR",
    "primary_device": "dev_u00042_0",
}


SCENARIOS = [
    {
        "name": "Normal daytime transaction (SAFE)",
        "txn": {
            "user_id": "u00042",
            "amount": 1200,
            "currency": "INR",
            "merchant_category": "UPI_P2P",
            "timestamp": datetime(2025, 11, 20, 11, 10),
            "device_id": "dev_u00042_0",
            "location_region": "BLR",
            "phone_activity_recent": False,
            "phone_activity_type": "none",
            "screen_sharing_detected": False,
            "recent_call_duration_sec": 0,
            "sms_keyword_flag": "none",
            "voice_risk_score": 10,
            "is_scam_call": 0,
            "deepfake_risk_score": 5,
        },
    },
    {
        "name": "KYC scam at 2-3 AM (BLOCK)",
        "txn": {
            "user_id": "u00042",
            "amount": 50000,
            "currency": "INR",
            "merchant_category": "UPI_P2P",
            "timestamp": datetime(2025, 11, 20, 2, 47),
            "device_id": "dev_u00042_2",
            "location_region": "DEL",
            "phone_activity_recent": True,
            "phone_activity_type": "kyc_call",
            "screen_sharing_detected": True,
            "recent_call_duration_sec": 320,
            "sms_keyword_flag": "kyc",
            "voice_risk_score": 90,
            "is_scam_call": 1,
            "deepfake_risk_score": 55,
        },
    },
    {
        "name": "Borderline caution case (CAUTION)",
        "txn": {
            "user_id": "u00042",
            "amount": 3000,
            "currency": "INR",
            "merchant_category": "UPI_MERCHANT",
            "timestamp": datetime(2025, 11, 20, 19, 15),
            "device_id": "dev_u00042_0",
            "location_region": "BLR",
            "phone_activity_recent": False,
            "phone_activity_type": "none",
            "screen_sharing_detected": False,
            "recent_call_duration_sec": 0,
            "sms_keyword_flag": "none",
            "voice_risk_score": 0,
            "is_scam_call": 0,
            "deepfake_risk_score": 0,
        },
    },
]


def main() -> None:
    for scenario in SCENARIOS:
        result = score_transaction(scenario["txn"], BASELINE)
        print("\n", scenario["name"])
        print("Decision:", result["decision"], "Risk:", round(result["risk_score"], 2))
        print("Explanation:", result["user_explanation"])


if __name__ == "__main__":
    main()
