"""Write a synthetic, multi-currency spending dataset to CSV.

Usage (from backend/):
    python scripts/generate_synthetic.py --users 300 --months 12 --seed 42 --out synthetic.csv
    python scripts/generate_synthetic.py --bank-style --out messy.csv   # statement-like notes

The same seed always gives the same file. Columns: user_id, archetype, expense_date,
category, note, currency, amount, base_currency, base_amount, is_anomaly.
"""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.analytics import synthetic  # noqa: E402

COLUMNS = ["user_id", "archetype", "expense_date", "category", "note", "currency", "amount",
           "base_currency", "base_amount", "is_anomaly"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--users", type=int, default=300)
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bank-style", action="store_true", help="rewrite notes like a bank")
    parser.add_argument("--out", type=Path, default=Path("synthetic_expenses.csv"))
    args = parser.parse_args()

    rows = synthetic.generate_population(args.users, args.months, args.seed)
    if args.bank_style:
        rng = np.random.default_rng(args.seed)
        for row in rows:
            row["note"] = synthetic.bank_style(row["note"], rng)

    with args.out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows):,} expenses for {args.users} people to {args.out}")


if __name__ == "__main__":
    main()
