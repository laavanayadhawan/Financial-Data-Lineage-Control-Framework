from __future__ import annotations

from typing import List, Tuple

import pandas as pd

from src.controls.base import ControlResult, ExceptionRecord, make_result


def check_instrument_mapping(
    trades_df: pd.DataFrame,
    instrument_master_df: pd.DataFrame,
    control_id: str,
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    valid_instruments = set(instrument_master_df["instrument_id"].dropna())
    failed_rows = trades_df[~trades_df["instrument_id"].isin(valid_instruments)]

    result = make_result(
        control_id=control_id,
        control_name="Instrument reference mapping check",
        category="Reference Data",
        table_name="trades",
        severity="CRITICAL",
        failed_records=len(failed_rows),
        threshold="All trade instruments must exist in instrument_master",
        pass_description="All traded instruments are mapped in the instrument master.",
        fail_description=f"{len(failed_rows)} trades reference instruments missing from the instrument master.",
    )

    exceptions: List[ExceptionRecord] = []
    for _, row in failed_rows.iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="trades",
                primary_key=str(row.get("trade_id")),
                issue_description=f"Instrument '{row.get('instrument_id')}' is missing from instrument_master.",
                suggested_root_cause="Reference data onboarding is incomplete or source sent an unknown instrument.",
                lineage_source="trades -> instrument_master -> positions_finance -> regulatory_report",
                downstream_impact="Trade cannot be enriched with asset class, currency, risk factor, or reporting attributes.",
            )
        )

    return result, exceptions


def check_inactive_instruments(
    trades_df: pd.DataFrame,
    instrument_master_df: pd.DataFrame,
    control_id: str,
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    instrument_status = instrument_master_df.set_index("instrument_id")["is_active"].to_dict()
    trade_status = trades_df["instrument_id"].map(instrument_status)
    failed_rows = trades_df[trade_status == False]  # noqa: E712

    result = make_result(
        control_id=control_id,
        control_name="Inactive instrument usage check",
        category="Reference Data",
        table_name="trades",
        severity="HIGH",
        failed_records=len(failed_rows),
        threshold="Trades should not reference inactive instruments",
        pass_description="No trades reference inactive instruments.",
        fail_description=f"{len(failed_rows)} trades reference inactive instruments.",
    )

    exceptions = []
    for _, row in failed_rows.iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="trades",
                primary_key=str(row.get("trade_id")),
                issue_description=f"Trade references inactive instrument '{row.get('instrument_id')}'.",
                suggested_root_cause="Instrument lifecycle status changed but source system still submitted activity.",
                lineage_source="instrument_master -> trades -> positions_finance",
                downstream_impact="Inactive instruments can distort reporting classification or cause rejected downstream records.",
            )
        )

    return result, exceptions


def reconcile_positions(
    front_office_df: pd.DataFrame,
    finance_df: pd.DataFrame,
    control_id: str,
    market_value_tolerance: float = 1.0,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    key = ["as_of_date", "book", "instrument_id"]
    merged = front_office_df.merge(
        finance_df,
        on=key,
        how="outer",
        suffixes=("_fo", "_finance"),
        indicator=True,
    )

    merged["quantity_diff"] = merged["quantity_fo"].fillna(0) - merged["quantity_finance"].fillna(0)
    merged["market_value_diff"] = merged["market_value_fo"].fillna(0) - merged["market_value_finance"].fillna(0)

    breaks = merged[
        (merged["_merge"] != "both")
        | (merged["quantity_diff"].abs() > 0)
        | (merged["market_value_diff"].abs() > market_value_tolerance)
    ].copy()

    result = make_result(
        control_id=control_id,
        control_name="Front-office vs finance position reconciliation",
        category="Reconciliation",
        table_name="positions",
        severity="CRITICAL",
        failed_records=len(breaks),
        threshold=f"quantity diff = 0 and market value diff <= {market_value_tolerance}",
        pass_description="Front-office and finance positions reconcile.",
        fail_description=f"{len(breaks)} position-level breaks found between front-office and finance views.",
    )

    exceptions: List[ExceptionRecord] = []
    for _, row in breaks.iterrows():
        primary_key = "|".join(str(row.get(col)) for col in key)
        if row.get("_merge") == "left_only":
            issue = "Position exists in front-office view but is missing from finance view."
            root_cause = "Finance feed may have dropped this position."
        elif row.get("_merge") == "right_only":
            issue = "Position exists in finance view but is missing from front-office view."
            root_cause = "Finance table may contain stale or manually adjusted position."
        else:
            issue = (
                f"Quantity diff={row.get('quantity_diff')}, "
                f"market value diff={round(float(row.get('market_value_diff')), 2)}."
            )
            root_cause = "Downstream finance transformation may have altered quantity or valuation."

        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="positions",
                primary_key=primary_key,
                issue_description=issue,
                suggested_root_cause=root_cause,
                lineage_source="trades -> positions_front_office -> positions_finance -> regulatory_report",
                downstream_impact="Finance/regulatory report may be misstated.",
            )
        )

    return result, exceptions, breaks


def validate_report_totals(
    finance_positions_df: pd.DataFrame,
    instrument_master_df: pd.DataFrame,
    report_df: pd.DataFrame,
    control_id: str,
    tolerance: float = 1.0,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    enriched = finance_positions_df.merge(instrument_master_df, on="instrument_id", how="left")
    expected = (
        enriched.groupby(["as_of_date", "book", "asset_class"], dropna=False, as_index=False)["market_value"]
        .sum()
        .rename(columns={"market_value": "expected_market_value"})
    )

    comparison = expected.merge(
        report_df,
        on=["as_of_date", "book", "asset_class"],
        how="outer",
        indicator=True,
    )
    comparison["difference"] = comparison["expected_market_value"].fillna(0) - comparison["total_market_value"].fillna(0)
    breaks = comparison[(comparison["_merge"] != "both") | (comparison["difference"].abs() > tolerance)].copy()

    result = make_result(
        control_id=control_id,
        control_name="Source-to-report aggregation validation",
        category="Reporting",
        table_name="regulatory_report",
        severity="CRITICAL",
        failed_records=len(breaks),
        threshold=f"absolute report difference <= {tolerance}",
        pass_description="Regulatory report totals match source finance positions.",
        fail_description=f"{len(breaks)} source-to-report aggregation breaks found.",
    )

    exceptions: List[ExceptionRecord] = []
    for _, row in breaks.iterrows():
        primary_key = f"{row.get('as_of_date')}|{row.get('book')}|{row.get('asset_class')}"
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="regulatory_report",
                primary_key=primary_key,
                issue_description=(
                    f"Expected market value={row.get('expected_market_value')}, "
                    f"reported market value={row.get('total_market_value')}, "
                    f"difference={round(float(row.get('difference')), 2)}."
                ),
                suggested_root_cause="Report aggregation or upstream finance position enrichment may be incorrect.",
                lineage_source="positions_finance -> instrument_master -> regulatory_report",
                downstream_impact="Regulatory and finance reporting totals may be misstated.",
            )
        )

    return result, exceptions, breaks


def reconcile_trades_to_positions(
    trades_df: pd.DataFrame,
    front_office_positions_df: pd.DataFrame,
    control_id: str,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    valid_trades = trades_df.dropna(subset=["book", "instrument_id", "quantity"])
    valid_trades = valid_trades[valid_trades["buy_sell"].isin(["BUY", "SELL"])]
    expected = valid_trades.groupby(["book", "instrument_id"], as_index=False)["quantity"].sum()
    expected = expected.rename(columns={"quantity": "expected_quantity"})

    actual = front_office_positions_df[["book", "instrument_id", "quantity"]].rename(columns={"quantity": "actual_quantity"})

    comparison = expected.merge(actual, on=["book", "instrument_id"], how="outer", indicator=True)
    comparison["quantity_diff"] = comparison["expected_quantity"].fillna(0) - comparison["actual_quantity"].fillna(0)
    breaks = comparison[(comparison["_merge"] != "both") | (comparison["quantity_diff"].abs() > 0)].copy()

    result = make_result(
        control_id=control_id,
        control_name="Trade-to-position quantity reconciliation",
        category="Reconciliation",
        table_name="positions_front_office",
        severity="HIGH",
        failed_records=len(breaks),
        threshold="Aggregated trade quantity must equal front-office position quantity",
        pass_description="Trade-level quantities reconcile to front-office positions.",
        fail_description=f"{len(breaks)} trade-to-position breaks found.",
    )

    exceptions: List[ExceptionRecord] = []
    for _, row in breaks.iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="positions_front_office",
                primary_key=f"{row.get('book')}|{row.get('instrument_id')}",
                issue_description=f"Quantity diff={row.get('quantity_diff')} between trades and front-office positions.",
                suggested_root_cause="Position aggregation may have missed trades or included stale adjustments.",
                lineage_source="trades -> positions_front_office",
                downstream_impact="Incorrect front-office positions can propagate into finance and reporting reconciliations.",
            )
        )

    return result, exceptions, breaks
