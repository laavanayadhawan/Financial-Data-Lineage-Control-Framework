import pandas as pd

from src.controls.data_quality_checks import check_duplicate_key, check_missing_values
from src.controls.reconciliation_checks import reconcile_positions, validate_report_totals
from src.controls.schema_checks import check_schema_drift


def test_schema_drift_detects_missing_column():
    df = pd.DataFrame({"trade_id": ["T1"], "book": ["EQ_BOOK_1"]})
    result, exceptions = check_schema_drift(
        df,
        table_name="trades",
        expected_columns=["trade_id", "book", "instrument_id"],
        control_id="TEST_SCHEMA_001",
    )

    assert result.status == "FAIL"
    assert result.failed_records == 1
    assert len(exceptions) == 1


def test_missing_values_detects_nulls():
    df = pd.DataFrame({"trade_id": ["T1", None], "book": ["EQ_BOOK_1", "EQ_BOOK_2"]})
    results, exceptions = check_missing_values(
        df,
        table_name="trades",
        required_columns=["trade_id"],
        control_id_prefix="TEST_MISS",
    )

    assert results[0].status == "FAIL"
    assert results[0].failed_records == 1
    assert len(exceptions) == 1


def test_duplicate_key_detects_duplicates():
    df = pd.DataFrame({"trade_id": ["T1", "T1", "T2"], "value": [10, 10, 20]})
    result, exceptions = check_duplicate_key(
        df,
        table_name="trades",
        key_columns=["trade_id"],
        control_id="TEST_UNIQ_001",
    )

    assert result.status == "FAIL"
    assert result.failed_records == 2
    assert len(exceptions) == 2


def test_position_reconciliation_passes_when_equal():
    front_office = pd.DataFrame(
        {
            "as_of_date": ["2026-01-31"],
            "book": ["EQ_BOOK_1"],
            "instrument_id": ["AAPL_US"],
            "quantity": [100],
            "market_value": [18000.0],
        }
    )
    finance = front_office.copy()

    result, exceptions, breaks = reconcile_positions(front_office, finance, control_id="TEST_REC_001")

    assert result.status == "PASS"
    assert breaks.empty
    assert exceptions == []


def test_position_reconciliation_fails_on_break():
    front_office = pd.DataFrame(
        {
            "as_of_date": ["2026-01-31"],
            "book": ["EQ_BOOK_1"],
            "instrument_id": ["AAPL_US"],
            "quantity": [100],
            "market_value": [18000.0],
        }
    )
    finance = front_office.copy()
    finance.loc[0, "quantity"] = 120

    result, exceptions, breaks = reconcile_positions(front_office, finance, control_id="TEST_REC_002")

    assert result.status == "FAIL"
    assert len(breaks) == 1
    assert len(exceptions) == 1


def test_report_validation_detects_wrong_total():
    finance_positions = pd.DataFrame(
        {
            "as_of_date": ["2026-01-31"],
            "book": ["EQ_BOOK_1"],
            "instrument_id": ["AAPL_US"],
            "quantity": [100],
            "market_value": [18000.0],
        }
    )
    instrument_master = pd.DataFrame(
        {
            "instrument_id": ["AAPL_US"],
            "asset_class": ["Equity"],
        }
    )
    report = pd.DataFrame(
        {
            "as_of_date": ["2026-01-31"],
            "book": ["EQ_BOOK_1"],
            "asset_class": ["Equity"],
            "total_market_value": [17000.0],
        }
    )

    result, exceptions, breaks = validate_report_totals(
        finance_positions,
        instrument_master,
        report,
        control_id="TEST_REP_001",
    )

    assert result.status == "FAIL"
    assert len(breaks) == 1
    assert len(exceptions) == 1
