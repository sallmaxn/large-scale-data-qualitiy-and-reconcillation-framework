"""
validation.py
Rule-based data quality validation engine.

Applies a configurable set of validation rules to a dataframe and
returns a validation report flagging every row that fails a rule,
along with the specific rule(s) it failed. This is the "data quality
framework" layer referenced in the resume.
"""

from dataclasses import dataclass, field
from typing import Callable, List
import pandas as pd
import numpy as np


@dataclass
class ValidationRule:
    name: str
    description: str
    check: Callable[[pd.DataFrame], pd.Series]  # returns boolean Series, True = PASS


class ValidationEngine:
    def __init__(self):
        self.rules: List[ValidationRule] = []
        self._register_default_rules()

    def _register_default_rules(self):
        self.add_rule(ValidationRule(
            name="AMOUNT_POSITIVE",
            description="Transaction amount must be positive",
            check=lambda df: df["amount"] > 0
        ))
        self.add_rule(ValidationRule(
            name="AMOUNT_RANGE",
            description="Amount must fall within plausible bounds (10 - 50,000)",
            check=lambda df: df["amount"].between(10, 50_000)
        ))
        self.add_rule(ValidationRule(
            name="ACCOUNT_ID_FORMAT",
            description="Account ID must match ACCxxxx format",
            check=lambda df: df["account_id"].astype(str).str.match(r"^ACC\d{4}$")
        ))
        self.add_rule(ValidationRule(
            name="CATEGORY_VALID",
            description="Category must be one of the known asset classes",
            check=lambda df: df["category"].isin(
                ["EQUITY", "BOND", "DERIVATIVE", "CASH", "COMMODITY"]
            )
        ))
        self.add_rule(ValidationRule(
            name="STATUS_VALID",
            description="Status must be a recognised settlement state",
            check=lambda df: df["status"].isin(["SETTLED", "PENDING", "FAILED"])
        ))
        self.add_rule(ValidationRule(
            name="NO_NULLS_CRITICAL",
            description="Critical fields (record_id, account_id, amount) must not be null",
            check=lambda df: df[["record_id", "account_id", "amount"]].notnull().all(axis=1)
        ))
        self.add_rule(ValidationRule(
            name="NO_DUPLICATE_RECORD_ID",
            description="record_id should be unique within a source",
            check=lambda df: ~df.duplicated(subset=["record_id"], keep=False)
        ))

    def add_rule(self, rule: ValidationRule):
        self.rules.append(rule)

    def run(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Runs all registered rules against df. Returns a copy of df with
        one boolean column per rule (RULE_<name>) and a summary column
        'is_valid' + 'failed_rules'.
        """
        result = df.copy()
        rule_cols = []
        for rule in self.rules:
            col = f"RULE_{rule.name}"
            try:
                result[col] = rule.check(df)
            except Exception:
                # If a rule errors on a row (e.g. type issue), treat as failure
                result[col] = False
            rule_cols.append(col)

        result["is_valid"] = result[rule_cols].all(axis=1)
        result["failed_rules"] = result.apply(
            lambda row: ",".join(
                rule.name for rule, col in zip(self.rules, rule_cols) if not row[col]
            ),
            axis=1
        )
        return result

    def summary(self, validated_df: pd.DataFrame) -> pd.DataFrame:
        """Returns pass/fail counts per rule."""
        rows = []
        for rule in self.rules:
            col = f"RULE_{rule.name}"
            passed = int(validated_df[col].sum())
            failed = int((~validated_df[col]).sum())
            rows.append({
                "rule": rule.name,
                "description": rule.description,
                "passed": passed,
                "failed": failed,
                "fail_rate_pct": round(100 * failed / len(validated_df), 3) if len(validated_df) else 0
            })
        return pd.DataFrame(rows)
