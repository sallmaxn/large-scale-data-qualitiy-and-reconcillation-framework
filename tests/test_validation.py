import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pandas as pd
import pytest
from validation import ValidationEngine


@pytest.fixture
def engine():
    return ValidationEngine()


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "record_id": [1, 2, 3, 4],
        "account_id": ["ACC0001", "ACC0002", "BADID", "ACC0004"],
        "category": ["EQUITY", "BOND", "CASH", "UNKNOWN"],
        "amount": [100.0, -50.0, 5000.0, 200.0],
        "status": ["SETTLED", "PENDING", "SETTLED", "FAILED"],
    })


def test_amount_positive_rule_flags_negative(engine, sample_df):
    result = engine.run(sample_df)
    assert result.loc[1, "RULE_AMOUNT_POSITIVE"] == False


def test_account_id_format_rule(engine, sample_df):
    result = engine.run(sample_df)
    assert result.loc[2, "RULE_ACCOUNT_ID_FORMAT"] == False
    assert result.loc[0, "RULE_ACCOUNT_ID_FORMAT"] == True


def test_category_valid_rule(engine, sample_df):
    result = engine.run(sample_df)
    assert result.loc[3, "RULE_CATEGORY_VALID"] == False


def test_valid_row_passes_all_rules(engine, sample_df):
    result = engine.run(sample_df)
    assert result.loc[0, "is_valid"] == True
    assert result.loc[0, "failed_rules"] == ""


def test_invalid_row_lists_failed_rules(engine, sample_df):
    result = engine.run(sample_df)
    assert "AMOUNT_POSITIVE" in result.loc[1, "failed_rules"]


def test_duplicate_record_id_flagged(engine):
    df = pd.DataFrame({
        "record_id": [1, 1],
        "account_id": ["ACC0001", "ACC0001"],
        "category": ["EQUITY", "EQUITY"],
        "amount": [100.0, 100.0],
        "status": ["SETTLED", "SETTLED"],
    })
    result = engine.run(df)
    assert result["RULE_NO_DUPLICATE_RECORD_ID"].sum() == 0


def test_summary_shapes_correctly(engine, sample_df):
    validated = engine.run(sample_df)
    summary = engine.summary(validated)
    assert set(summary.columns) == {"rule", "description", "passed", "failed", "fail_rate_pct"}
    assert len(summary) == len(engine.rules)
