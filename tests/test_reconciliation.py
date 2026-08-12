import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pandas as pd
from reconciliation import reconcile, build_issue_log


def make_pair():
    df_a = pd.DataFrame({
        "record_id": [1, 2, 3, 4, 5],
        "account_id": ["ACC0001"] * 5,
        "category": ["EQUITY"] * 5,
        "amount": [100.0, 200.0, 300.0, 400.0, 500.0],
        "status": ["SETTLED"] * 5,
    })
    # 1: exact match, 2: within tolerance, 3: L1 drift, 4: missing in B, 5(dup): corrupt/L2
    df_b = pd.DataFrame({
        "record_id": [1, 2, 3, 5, 5],
        "account_id": ["ACC0001"] * 5,
        "category": ["EQUITY"] * 5,
        "amount": [100.0, 201.0, 350.0, 50000.0, 50000.0],  # 3=~16% drift, 5=corrupt(100x-ish), 5 dup
        "status": ["SETTLED"] * 5,
    })
    return df_a, df_b


def test_matched_records_identified():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    matched_ids = set(result.matched["record_id"])
    assert 1 in matched_ids
    assert 2 in matched_ids  # within 2% tolerance


def test_missing_in_b_detected():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    assert 4 in set(result.missing_in_b["record_id"])


def test_duplicate_detected():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    assert len(result.duplicates_in_b) == 1
    assert result.duplicates_in_b.iloc[0]["record_id"] == 5


def test_l1_vs_l2_severity_classification():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    mismatches = result.amount_mismatches.set_index("record_id")
    assert mismatches.loc[3, "severity"] == "L1"
    assert mismatches.loc[5, "severity"] == "L2"


def test_issue_log_contains_all_categories():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    log = build_issue_log(result)
    issue_types = set(log["issue_type"])
    assert "AMOUNT_MISMATCH" in issue_types
    assert "MISSING_IN_SOURCE_B" in issue_types
    assert "DUPLICATE_RECORD" in issue_types


def test_issue_log_sorted_l2_first():
    df_a, df_b = make_pair()
    result = reconcile(df_a, df_b)
    log = build_issue_log(result)
    severities = log["severity"].tolist()
    first_l1_idx = severities.index("L1") if "L1" in severities else len(severities)
    assert all(s == "L2" for s in severities[:first_l1_idx])
