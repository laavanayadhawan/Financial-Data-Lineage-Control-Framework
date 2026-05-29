# Financial Data Lineage & Control Framework

A Python/SQL project that simulates an institutional finance data-control environment across trades, positions, market data, reference data, risk factors, and regulatory reporting outputs.

## Problem Statement

Financial and regulatory reporting pipelines depend on many upstream systems. A small issue in a trade feed, market price, reference-data mapping, or position transformation can flow downstream into finance reports and risk outputs.

This project builds an automated control framework that detects, explains, and reports such issues.

It answers questions such as:

- Did all front-office positions reconcile with finance positions?
- Are trade instruments properly mapped to reference data?
- Are prices stale or missing?
- Did the final report correctly aggregate source positions?
- Which upstream source caused a downstream reporting issue?
- Which controls failed and how severe are the failures?

## Architecture

```text
Trades System
      |
      v
Front Office Positions
      |
      v
Finance Positions ---- Instrument Master
      |                  |
      v                  v
Enriched Positions <---- Market Prices / Risk Factors
      |
      v
Regulatory Report
      |
      v
Control Results / Exceptions / Scorecards / Lineage Graph
```

## Tech Stack

- Python
- Pandas
- NumPy
- SQL
- DuckDB if installed, otherwise SQLite fallback
- Scikit-learn
- NetworkX
- Matplotlib
- Pytest

## Project Structure

```text
financial-data-lineage-control-framework/

├── data/
│   ├── raw/                  # Synthetic source datasets
│   └── processed/            # SQLite/DuckDB database files
│
├── sql/                      # Example SQL used by the pipeline
│   ├── create_tables.sql
│   ├── transform_positions.sql
│   └── generate_report.sql
│
├── src/
│   ├── config.py
│   ├── generate_data.py
│   ├── database.py
│   ├── pipeline.py
│   ├── main.py
│   │
│   ├── controls/
│   │   ├── base.py
│   │   ├── schema_checks.py
│   │   ├── data_quality_checks.py
│   │   ├── reconciliation_checks.py
│   │   ├── statistical_checks.py
│   │   └── lineage_checks.py
│   │
│   └── reports/
│       ├── exception_report.py
│       └── scorecard.py
│
├── outputs/                  # Generated reports and lineage graph
├── tests/                    # Pytest tests
├── requirements.txt
└── README.md
```

## Synthetic Data Sources

The project generates realistic synthetic finance datasets:

| Dataset | Description |
|---|---|
| `trades.csv` | Trade-level feed from a front-office trading system |
| `positions_front_office.csv` | Front-office position view aggregated from trades |
| `positions_finance.csv` | Finance position view after downstream transformations |
| `market_prices.csv` | Vendor prices and update timestamps |
| `instrument_master.csv` | Security/reference-data master |
| `risk_factors.csv` | Risk factor values by date |
| `regulatory_report.csv` | Final finance/regulatory reporting output |

The data generator intentionally injects realistic issues:

- Duplicate trade IDs
- Missing trade fields
- Broken instrument mappings
- Stale market prices
- Front-office vs finance position breaks
- Market value outliers
- Incorrect regulatory report totals
- Schema drift simulation

## Controls Implemented

| Category | Controls |
|---|---|
| Schema | Missing columns, unexpected columns |
| Completeness | Missing required values |
| Uniqueness | Duplicate trade IDs, duplicate key checks |
| Validity | Invalid buy/sell values, invalid currencies, invalid quantities |
| Reference Data | Missing instrument-master mappings, inactive instruments |
| Market Data | Missing prices, stale prices |
| Reconciliation | FO vs Finance position reconciliation, trade-to-position reconciliation |
| Reporting | Source-to-report aggregation validation |
| Statistical | Z-score, IQR, Isolation Forest anomaly detection |
| Lineage | Source-to-target dependency map and downstream impact annotations |

## How to Run

Create an environment and install dependencies:

```bash
pip install -r requirements.txt
```

Run the full pipeline:

```bash
python -m src.main --as-of-date 2026-01-31 --regenerate-data
```

Or run from inside the project folder:

```bash
python src/main.py --as-of-date 2026-01-31 --regenerate-data
```

Run tests:

```bash
pytest -q
```

## Outputs

After running the project, the `outputs/` folder contains:

| File | Purpose |
|---|---|
| `control_results.csv` | Pass/fail result for every control |
| `exception_report.csv` | Detailed failed-record report with lineage and impact |
| `data_quality_scorecard.csv` | Scorecard by control category |
| `severity_summary.csv` | Failed controls grouped by severity |
| `control_summary.md` | Human-readable summary |
| `lineage_graph.png` | Source-to-report lineage graph |

## Example Control Result

```text
control_id: CTRL_REC_001
control_name: Front-office vs finance position reconciliation
category: Reconciliation
severity: CRITICAL
status: FAIL
failed_records: 8
description: 8 position-level breaks found between front-office and finance views.
```

## Example Exception

```text
exception_id: EXC_000012
control_name: Front-office vs finance position reconciliation
severity: CRITICAL
table_name: positions
primary_key: 2026-01-31|EQ_BOOK_1|AAPL_US
issue_description: Quantity differs by 350 and market value differs by 67200.50.
suggested_root_cause: Downstream finance transformation may have dropped or altered a position.
lineage_source: trades -> positions_front_office -> positions_finance -> regulatory_report
downstream_impact: Finance/regulatory report may be misstated.
```
