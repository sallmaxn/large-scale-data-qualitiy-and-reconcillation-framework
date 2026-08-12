"""
anomaly_detection.py
Statistical anomaly detection over the reconciled dataset:
- Z-score based outlier detection on transaction amounts (per category)
- IQR-based outlier detection as a cross-check
- Per-account trend flags (sudden spend spikes)

This is the "statistical anomaly detection" component referenced in the
resume, applied on top of the reconciliation output.
"""

import pandas as pd
import numpy as np

Z_THRESHOLD = 3.0


def zscore_outliers(df: pd.DataFrame, value_col: str = "amount", group_col: str = "category") -> pd.DataFrame:
    """Flags rows whose value is a statistical outlier within its category group."""
    df = df.copy()

    group_mean = df.groupby(group_col)[value_col].transform("mean")
    group_std = df.groupby(group_col)[value_col].transform(lambda s: s.std(ddof=0))

    zscore = (df[value_col] - group_mean) / group_std
    zscore = zscore.where(group_std > 0, 0.0).fillna(0.0)

    df["zscore"] = zscore
    df["is_outlier_zscore"] = df["zscore"].abs() > Z_THRESHOLD
    return df


def iqr_outliers(df: pd.DataFrame, value_col: str = "amount", group_col: str = "category") -> pd.DataFrame:
    """Flags rows outside 1.5*IQR bounds within each category group."""
    df = df.copy()
    flags = pd.Series(False, index=df.index)

    for _, group in df.groupby(group_col):
        q1, q3 = group[value_col].quantile([0.25, 0.75])
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        out_of_bounds = (group[value_col] < lower) | (group[value_col] > upper)
        flags.loc[group.index] = out_of_bounds

    df["is_outlier_iqr"] = flags
    return df


def account_spike_flags(df: pd.DataFrame, value_col: str = "amount", account_col: str = "account_id") -> pd.DataFrame:
    """
    Flags accounts whose total transaction volume is far above the
    population average — a simple threshold-monitoring style check
    for concentration risk.
    """
    totals = df.groupby(account_col)[value_col].sum()
    mu, sigma = totals.mean(), totals.std(ddof=0)
    threshold = mu + Z_THRESHOLD * sigma
    spiking_accounts = totals[totals > threshold].index.tolist()
    return pd.DataFrame({
        "account_id": spiking_accounts,
        "total_amount": totals.loc[spiking_accounts].values,
        "population_mean": mu,
        "threshold": threshold
    }).sort_values("total_amount", ascending=False)


def run_anomaly_detection(df: pd.DataFrame) -> dict:
    df_z = zscore_outliers(df)
    df_full = iqr_outliers(df_z)
    spikes = account_spike_flags(df)

    combined_outliers = df_full[df_full["is_outlier_zscore"] | df_full["is_outlier_iqr"]]

    return {
        "flagged_transactions": combined_outliers,
        "account_spikes": spikes,
        "outlier_count": len(combined_outliers),
        "outlier_rate_pct": round(100 * len(combined_outliers) / len(df), 3) if len(df) else 0
    }
