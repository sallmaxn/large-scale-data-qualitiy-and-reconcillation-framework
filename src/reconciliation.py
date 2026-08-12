"""
reconciliation.py
Core reconciliation logic between two data sources (e.g. internal ledger
vs external/gateway export). Classifies discrepancies into L1 (auto-
resolvable / tolerance-level) and L2 (requires escalation) severity,
matching the "L1 & L2 data quality issue resolution" workflow on the resume.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass

AMOUNT_TOLERANCE_PCT = 0.02  # 2% drift is considered L1 (rounding/FX noise)


@dataclass
class ReconciliationResult:
    matched: pd.DataFrame
    amount_mismatches: pd.DataFrame
    missing_in_b: pd.DataFrame
    missing_in_a: pd.DataFrame
    duplicates_in_b: pd.DataFrame


def reconcile(df_a: pd.DataFrame, df_b: pd.DataFrame) -> ReconciliationResult:
    # Flag duplicates in B before merging (double-booked records)
    dup_mask = df_b.duplicated(subset=["record_id"], keep="first")
    duplicates_in_b = df_b[dup_mask].copy()
    df_b_clean = df_b[~dup_mask].copy()

    merged = df_a.merge(
        df_b_clean,
        on="record_id",
        how="outer",
        suffixes=("_a", "_b"),
        indicator=True
    )

    missing_in_b = merged[merged["_merge"] == "left_only"].copy()
    missing_in_a = merged[merged["_merge"] == "right_only"].copy()
    both = merged[merged["_merge"] == "both"].copy()

    both["amount_diff"] = (both["amount_a"] - both["amount_b"]).abs()
    both["amount_diff_pct"] = both["amount_diff"] / both["amount_a"].replace(0, np.nan)

    mismatch_mask = both["amount_diff_pct"] > AMOUNT_TOLERANCE_PCT
    # negative or absurd (100x) amounts are always L2 regardless of pct diff
    corrupt_mask = (both["amount_b"] < 0) | (both["amount_b"] > both["amount_a"] * 20)

    both["severity"] = np.select(
        [corrupt_mask, mismatch_mask],
        ["L2", "L1"],
        default="MATCH"
    )

    matched = both[both["severity"] == "MATCH"].copy()
    amount_mismatches = both[both["severity"].isin(["L1", "L2"])].copy()

    return ReconciliationResult(
        matched=matched,
        amount_mismatches=amount_mismatches,
        missing_in_b=missing_in_b,
        missing_in_a=missing_in_a,
        duplicates_in_b=duplicates_in_b
    )


def build_issue_log(result: ReconciliationResult) -> pd.DataFrame:
    """
    Flattens all discrepancies into a single audit-ready issue log with
    severity, issue type, and diagnostic details — the artifact that
    would get escalated to senior engineering in a real workflow.
    """
    rows = []

    for _, r in result.amount_mismatches.iterrows():
        rows.append({
            "record_id": r["record_id"],
            "issue_type": "AMOUNT_MISMATCH",
            "severity": r["severity"],
            "detail": f"A={r['amount_a']:.2f} B={r['amount_b']:.2f} diff_pct={r['amount_diff_pct']:.4f}"
        })

    for _, r in result.missing_in_b.iterrows():
        rows.append({
            "record_id": r["record_id"],
            "issue_type": "MISSING_IN_SOURCE_B",
            "severity": "L2",
            "detail": f"Present in A (amount={r['amount_a']:.2f}) but absent in B"
        })

    for _, r in result.missing_in_a.iterrows():
        rows.append({
            "record_id": r["record_id"],
            "issue_type": "MISSING_IN_SOURCE_A",
            "severity": "L2",
            "detail": f"Present in B (amount={r['amount_b']:.2f}) but absent in A"
        })

    for _, r in result.duplicates_in_b.iterrows():
        rows.append({
            "record_id": r["record_id"],
            "issue_type": "DUPLICATE_RECORD",
            "severity": "L1",
            "detail": f"Duplicate booking in Source B, amount={r['amount']:.2f}"
        })

    log = pd.DataFrame(rows)
    if not log.empty:
        log = log.sort_values(
            by="severity", key=lambda s: s.map({"L2": 0, "L1": 1})
        ).reset_index(drop=True)
    return log
