"""
generate_data.py
Generates synthetic multi-source transactional data (Source A and Source B)
to simulate a real-world reconciliation scenario between two systems
(e.g. an internal ledger vs a payment gateway export).

Injects controlled discrepancies (amount mismatches, missing records,
duplicate records, and out-of-range values) so the reconciliation
engine has real work to do.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import argparse
import os

RNG_SEED = 42


def generate_source_a(n_records: int, seed: int = RNG_SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start_date = datetime(2026, 1, 1)

    record_ids = np.arange(1, n_records + 1)
    dates = [start_date + timedelta(days=int(d)) for d in rng.integers(0, 180, n_records)]
    amounts = np.round(rng.normal(loc=5000, scale=1800, size=n_records), 2)
    amounts = np.clip(amounts, 10, None)
    accounts = rng.choice([f"ACC{str(i).zfill(4)}" for i in range(1, 501)], n_records)
    categories = rng.choice(
        ["EQUITY", "BOND", "DERIVATIVE", "CASH", "COMMODITY"], n_records,
        p=[0.35, 0.25, 0.15, 0.15, 0.10]
    )
    status = rng.choice(["SETTLED", "PENDING", "FAILED"], n_records, p=[0.88, 0.09, 0.03])

    df = pd.DataFrame({
        "record_id": record_ids,
        "txn_date": dates,
        "account_id": accounts,
        "category": categories,
        "amount": amounts,
        "status": status,
        "source": "SOURCE_A"
    })
    return df


def inject_discrepancies(df_a: pd.DataFrame, seed: int = RNG_SEED) -> pd.DataFrame:
    """
    Builds Source B as a derived-but-imperfect mirror of Source A:
    - ~4% of amounts drift (rounding/FX/timing differences)
    - ~2% of records are missing entirely (dropped in transit)
    - ~1% are duplicated (double-booked)
    - ~1% have corrupted/out-of-range amounts (data entry errors)
    """
    rng = np.random.default_rng(seed + 1)
    df_b = df_a.copy()
    df_b["source"] = "SOURCE_B"

    n = len(df_b)

    # Amount drift
    drift_idx = rng.choice(n, size=int(n * 0.04), replace=False)
    drift_pct = rng.normal(0, 0.015, size=len(drift_idx))
    df_b.loc[drift_idx, "amount"] = np.round(
        df_b.loc[drift_idx, "amount"] * (1 + drift_pct), 2
    )

    # Missing records (drop from B)
    missing_idx = rng.choice(n, size=int(n * 0.02), replace=False)
    df_b = df_b.drop(index=missing_idx)

    # Duplicate records
    dup_candidates = df_b.sample(n=int(n * 0.01), random_state=seed + 2)
    df_b = pd.concat([df_b, dup_candidates], ignore_index=True)

    # Corrupted / out-of-range amounts
    corrupt_idx = rng.choice(df_b.index, size=max(1, int(n * 0.01)), replace=False)
    df_b.loc[corrupt_idx, "amount"] = df_b.loc[corrupt_idx, "amount"] * rng.choice(
        [-1, 100], size=len(corrupt_idx)
    )

    return df_b.reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic reconciliation dataset")
    parser.add_argument("--records", type=int, default=100_000, help="Number of base records")
    parser.add_argument("--outdir", type=str, default="../data", help="Output directory")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    print(f"Generating {args.records:,} base records for Source A...")
    df_a = generate_source_a(args.records)

    print("Deriving Source B with injected discrepancies...")
    df_b = inject_discrepancies(df_a)

    a_path = os.path.join(args.outdir, "source_a.csv")
    b_path = os.path.join(args.outdir, "source_b.csv")
    df_a.to_csv(a_path, index=False)
    df_b.to_csv(b_path, index=False)

    print(f"Source A: {len(df_a):,} records -> {a_path}")
    print(f"Source B: {len(df_b):,} records -> {b_path}")


if __name__ == "__main__":
    main()
