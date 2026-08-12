import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pandas as pd
import numpy as np
from anomaly_detection import zscore_outliers, iqr_outliers, account_spike_flags, run_anomaly_detection


def make_df():
    rng = np.random.default_rng(0)
    normal_vals = rng.normal(100, 10, 200)
    outliers = [1000, 1200, -500]  # extreme outliers
    amounts = np.concatenate([normal_vals, outliers])
    return pd.DataFrame({
        "record_id": range(len(amounts)),
        "account_id": ["ACC0001"] * len(amounts),
        "category": ["EQUITY"] * len(amounts),
        "amount": amounts,
    })


def test_zscore_flags_extreme_values():
    df = make_df()
    result = zscore_outliers(df)
    assert result["is_outlier_zscore"].sum() >= 2


def test_iqr_flags_extreme_values():
    df = make_df()
    result = iqr_outliers(df)
    assert result["is_outlier_iqr"].sum() >= 2


def test_zscore_no_false_positives_on_uniform_data():
    df = pd.DataFrame({
        "record_id": range(50),
        "account_id": ["ACC0001"] * 50,
        "category": ["EQUITY"] * 50,
        "amount": [100.0] * 50,  # zero variance
    })
    result = zscore_outliers(df)
    assert result["is_outlier_zscore"].sum() == 0


def test_account_spike_detection():
    rng = np.random.default_rng(1)
    n_normal_accounts = 50
    rows = []
    rid = 0
    for i in range(n_normal_accounts):
        for _ in range(5):
            rows.append((rid, f"ACC{i:04d}", "EQUITY", float(rng.normal(100, 15))))
            rid += 1
    # one account with a huge concentration of volume
    for _ in range(5):
        rows.append((rid, "ACC9999", "EQUITY", 50000.0))
        rid += 1

    df = pd.DataFrame(rows, columns=["record_id", "account_id", "category", "amount"])
    spikes = account_spike_flags(df)
    assert "ACC9999" in spikes["account_id"].values


def test_run_anomaly_detection_returns_expected_keys():
    df = make_df()
    result = run_anomaly_detection(df)
    assert set(result.keys()) == {
        "flagged_transactions", "account_spikes", "outlier_count", "outlier_rate_pct"
    }
    assert result["outlier_count"] >= 2
