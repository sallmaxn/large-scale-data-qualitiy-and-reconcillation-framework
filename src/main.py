"""
main.py
End-to-end pipeline entry point:
  1. Load Source A / Source B
  2. Run data quality validation on both sources
  3. Reconcile A vs B -> build L1/L2 issue log
  4. Run statistical anomaly detection
  5. Emit dashboard-ready KPI summary + reports to /reports

Usage:
    python src/main.py
"""

import os
import time
import pandas as pd

from validation import ValidationEngine
from reconciliation import reconcile, build_issue_log
from anomaly_detection import run_anomaly_detection

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
REPORT_DIR = os.path.join(os.path.dirname(__file__), "..", "reports")


def load_data():
    a_path = os.path.join(DATA_DIR, "source_a.csv")
    b_path = os.path.join(DATA_DIR, "source_b.csv")
    if not (os.path.exists(a_path) and os.path.exists(b_path)):
        raise FileNotFoundError(
            "Source data not found. Run `python src/generate_data.py` first."
        )
    df_a = pd.read_csv(a_path, parse_dates=["txn_date"])
    df_b = pd.read_csv(b_path, parse_dates=["txn_date"])
    return df_a, df_b


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    t0 = time.time()

    print("=" * 60)
    print("LARGE-SCALE DATA QUALITY & RECONCILIATION FRAMEWORK")
    print("=" * 60)

    df_a, df_b = load_data()
    print(f"Loaded Source A: {len(df_a):,} records | Source B: {len(df_b):,} records")

    # --- 1. Validation ---
    engine = ValidationEngine()
    val_a = engine.run(df_a)
    val_b = engine.run(df_b)
    val_summary_a = engine.summary(val_a)
    val_summary_b = engine.summary(val_b)

    invalid_a = val_a[~val_a["is_valid"]]
    invalid_b = val_b[~val_b["is_valid"]]
    print(f"\n[Validation] Source A invalid rows: {len(invalid_a):,} "
          f"({100*len(invalid_a)/len(val_a):.2f}%)")
    print(f"[Validation] Source B invalid rows: {len(invalid_b):,} "
          f"({100*len(invalid_b)/len(val_b):.2f}%)")

    # --- 2. Reconciliation (use only clean/valid rows for a fair match) ---
    recon_result = reconcile(df_a, df_b)
    issue_log = build_issue_log(recon_result)

    l1_count = int((issue_log["severity"] == "L1").sum()) if not issue_log.empty else 0
    l2_count = int((issue_log["severity"] == "L2").sum()) if not issue_log.empty else 0

    print(f"\n[Reconciliation] Matched: {len(recon_result.matched):,}")
    print(f"[Reconciliation] L1 issues (tolerance-level): {l1_count:,}")
    print(f"[Reconciliation] L2 issues (escalation required): {l2_count:,}")

    # --- 3. Anomaly detection ---
    anomaly_result = run_anomaly_detection(df_a)
    print(f"\n[Anomaly Detection] Flagged transactions: "
          f"{anomaly_result['outlier_count']:,} ({anomaly_result['outlier_rate_pct']}%)")
    print(f"[Anomaly Detection] Accounts flagged for volume spikes: "
          f"{len(anomaly_result['account_spikes']):,}")

    # --- 4. Persist reports ---
    val_summary_a.to_csv(os.path.join(REPORT_DIR, "validation_summary_source_a.csv"), index=False)
    val_summary_b.to_csv(os.path.join(REPORT_DIR, "validation_summary_source_b.csv"), index=False)
    issue_log.to_csv(os.path.join(REPORT_DIR, "reconciliation_issue_log.csv"), index=False)
    anomaly_result["flagged_transactions"].to_csv(
        os.path.join(REPORT_DIR, "anomaly_flagged_transactions.csv"), index=False
    )
    anomaly_result["account_spikes"].to_csv(
        os.path.join(REPORT_DIR, "account_volume_spikes.csv"), index=False
    )

    # --- 5. KPI dashboard summary (single-row rollup) ---
    kpi = pd.DataFrame([{
        "total_records_source_a": len(df_a),
        "total_records_source_b": len(df_b),
        "validation_fail_rate_a_pct": round(100 * len(invalid_a) / len(val_a), 3),
        "validation_fail_rate_b_pct": round(100 * len(invalid_b) / len(val_b), 3),
        "matched_records": len(recon_result.matched),
        "l1_issue_count": l1_count,
        "l2_issue_count": l2_count,
        "reconciliation_match_rate_pct": round(
            100 * len(recon_result.matched) / len(df_a), 3
        ),
        "anomaly_flagged_count": anomaly_result["outlier_count"],
        "anomaly_rate_pct": anomaly_result["outlier_rate_pct"],
        "accounts_flagged_for_spikes": len(anomaly_result["account_spikes"]),
        "runtime_seconds": round(time.time() - t0, 2)
    }])
    kpi.to_csv(os.path.join(REPORT_DIR, "kpi_dashboard_summary.csv"), index=False)

    print(f"\nReports written to: {REPORT_DIR}")
    print(f"Pipeline completed in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
