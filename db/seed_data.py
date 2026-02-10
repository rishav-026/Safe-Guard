import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

REGIONS = ["BLR", "MUM", "DEL", "HYD", "CHE", "PUN"]


def main() -> None:
    rng = random.Random(42)
    users = [(uuid.uuid4(), name) for name in ["Priya", "Arjun", "Neha", "Ravi", "Anita"]]
    lines = []

    for user_id, name in users:
        lines.append(
            "INSERT INTO users (id, name) VALUES "
            f"('{user_id}', '{name}');"
        )
        avg = rng.uniform(900, 7000)
        std = avg * rng.uniform(0.3, 0.7)
        region = rng.choice(REGIONS)
        hours = rng.choice(["day", "night"])
        device = f"dev_{user_id.hex[:6]}_0"
        lines.append(
            "INSERT INTO user_baselines "
            "(user_id, baseline_avg_amount, baseline_std_amount, baseline_usual_hours, baseline_usual_regions, primary_device) "
            f"VALUES ('{user_id}', {avg:.2f}, {std:.2f}, '{hours}', '{region}', '{device}');"
        )

        for _ in range(8):
            amount = rng.uniform(avg * 0.6, avg * 1.4)
            ts = datetime.utcnow() - timedelta(hours=rng.randint(1, 500))
            decision = rng.choices(["SAFE", "CAUTION", "BLOCK"], weights=[0.7, 0.2, 0.1], k=1)[0]
            risk_score = rng.uniform(10, 90)
            lines.append(
                "INSERT INTO transactions (user_id, amount, timestamp, location_region, decision, risk_score) "
                f"VALUES ('{user_id}', {amount:.2f}, '{ts.isoformat()}Z', '{region}', '{decision}', {risk_score:.2f});"
            )

    out_path = Path("db/seed.sql")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print("Wrote seed data to", out_path)


if __name__ == "__main__":
    main()
