# Large-Scale Data Quality & Reconciliation Framework

A Python framework that validates, reconciles, and monitors large-scale
multi-source structured data — built to mirror real-world data operations
workflows (e.g. internal ledger vs external/gateway exports) commonly seen
in fintech, hedge fund, and asset management data teams.

Processes **100K+ records** with rule-based validation, L1/L2 issue
classification, statistical anomaly detection, and dashboard-ready
KPI reporting.

## What it does

1. **Data Quality Validation** — a configurable rule engine (`src/validation.py`)
   checks every record against 7 validation rules (format, range, nulls,
   duplicates, referential category checks) and produces a per-rule
   pass/fail summary.

2. **Reconciliation Engine** — (`src/reconciliation.py`) matches records
   across two sources by ID and classifies every discrepancy:
   - **L1 (tolerance-level)** — amount drift within tolerance, likely
     rounding/FX/timing noise, auto-resolvable
   - **L2 (escalation required)** — missing records, duplicate bookings,
     corrupted/out-of-range amounts — flagged for manual review

3. **Statistical Anomaly Detection** — (`src/anomaly_detection.py`) applies
   Z-score and IQR outlier detection per category, plus account-level
   volume spike / concentration-risk flags.

4. **Reporting** — (`src/main.py`) runs the full pipeline end-to-end and
   emits a single-row KPI dashboard summary plus detailed CSV reports to
   `/reports`, ready to plug into Power BI / Excel.

## Sample results (100,000 base records)

| Metric | Value |
|---|---|
| Source A records | 100,000 |
| Source B records | 99,000 |
| Reconciliation match rate | 96.3% |
| L1 issues (tolerance-level) | 1,720 |
| L2 issues (escalation required) | 2,993 |
| Anomaly-flagged transactions | 736 (0.74%) |
| Pipeline runtime | ~4 seconds |

Full sample output is in [`reports/`](reports) — this run is committed so
you can see real output without regenerating the data.

## Project structure

```
salman-data-recon/
├── src/
│   ├── generate_data.py      # synthetic multi-source dataset generator
│   ├── validation.py         # rule-based data quality engine
│   ├── reconciliation.py     # A vs B matching + L1/L2 classification
│   ├── anomaly_detection.py  # z-score / IQR / account spike detection
│   └── main.py                # end-to-end pipeline entry point
├── tests/                     # pytest unit tests for all core modules
├── data/                      # generated source data (samples committed)
├── reports/                   # pipeline output (KPI summary, issue logs)
└── requirements.txt
```

## Running it

```bash
pip install -r requirements.txt

# Generate synthetic multi-source data (default: 100,000 records)
python src/generate_data.py --records 100000

# Run the full pipeline
python src/main.py

# Run tests
pytest tests/ -v
```

## Design notes

- **Why synthetic data with injected discrepancies?** Real reconciliation
  datasets aren't public. `generate_data.py` builds Source A, then derives
  Source B as an imperfect mirror — injecting amount drift, missing
  records, duplicates, and corrupted values at realistic rates — so the
  reconciliation logic has genuine discrepancies to classify, not just
  clean data.
- **Why L1/L2 severity?** This mirrors how real data ops teams triage
  issues: small tolerance-level drift gets auto-classified and doesn't
  need a human, while missing records, duplicates, and out-of-range
  values get escalated with full diagnostic detail attached.
- **Why both Z-score and IQR?** Z-score is sensitive to sample size and
  assumes roughly normal data; IQR is more robust to skew. Running both
  and combining flags reduces false negatives from relying on a single
  method.

## Tech stack

Python · Pandas · NumPy · pytest
