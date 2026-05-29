from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

from src.config import DEFAULT_AS_OF_DATE, DEFAULT_RANDOM_SEED, RAW_DATA_DIR


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def build_instrument_master() -> pd.DataFrame:
    rows = [
        ("AAPL_US", "AAPL", "Equity", "Technology", "US", "USD", "RF_US_TECH", True),
        ("MSFT_US", "MSFT", "Equity", "Technology", "US", "USD", "RF_US_TECH", True),
        ("JPM_US", "JPM", "Equity", "Financials", "US", "USD", "RF_US_FIN", True),
        ("GS_US", "GS", "Equity", "Financials", "US", "USD", "RF_US_FIN", True),
        ("UST10Y", "UST10Y", "Bond", "Rates", "US", "USD", "RF_US_RATES", True),
        ("GER10Y", "GER10Y", "Bond", "Rates", "DE", "EUR", "RF_EU_RATES", True),
        ("EURUSD", "EURUSD", "FX", "FX", "EU", "USD", "RF_FX_EURUSD", True),
        ("GBPUSD", "GBPUSD", "FX", "FX", "UK", "USD", "RF_FX_GBPUSD", True),
        ("GOLD_SPOT", "XAU", "Commodity", "Metals", "GLOBAL", "USD", "RF_GOLD", True),
        ("OIL_WTI", "WTI", "Commodity", "Energy", "US", "USD", "RF_OIL", True),
        ("OLD_BOND", "OLDB", "Bond", "Credit", "US", "USD", "RF_US_CREDIT", False),
    ]

    return pd.DataFrame(
        rows,
        columns=[
            "instrument_id",
            "ticker",
            "asset_class",
            "sector",
            "country",
            "currency",
            "risk_factor_id",
            "is_active",
        ],
    )


def build_market_prices(as_of_date: str, rng: np.random.Generator) -> pd.DataFrame:
    base_prices = {
        "AAPL_US": 185.0,
        "MSFT_US": 410.0,
        "JPM_US": 198.0,
        "GS_US": 455.0,
        "UST10Y": 97.5,
        "GER10Y": 99.2,
        "EURUSD": 1.08,
        "GBPUSD": 1.27,
        "GOLD_SPOT": 2300.0,
        "OIL_WTI": 78.5,
        "OLD_BOND": 82.0,
    }

    as_of = pd.to_datetime(as_of_date)
    rows = []

    for instrument_id, base_price in base_prices.items():
        random_move = rng.normal(0, 0.02)
        price = round(base_price * (1 + random_move), 4)
        update_lag = int(rng.integers(0, 3))

        rows.append(
            {
                "price_date": as_of_date,
                "instrument_id": instrument_id,
                "price": price,
                "currency": "EUR" if instrument_id == "GER10Y" else "USD",
                "vendor": "VENDOR_A",
                "last_updated_timestamp": (as_of - pd.Timedelta(days=update_lag)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    prices = pd.DataFrame(rows)

    # Inject a stale price issue.
    prices.loc[prices["instrument_id"] == "GOLD_SPOT", "last_updated_timestamp"] = (
        as_of - pd.Timedelta(days=9)
    ).strftime("%Y-%m-%d %H:%M:%S")

    # Inject a suspicious price outlier.
    prices.loc[prices["instrument_id"] == "OIL_WTI", "price"] *= 2.7

    return prices


def build_risk_factors(as_of_date: str, rng: np.random.Generator) -> pd.DataFrame:
    factor_ids = [
        "RF_US_TECH",
        "RF_US_FIN",
        "RF_US_RATES",
        "RF_EU_RATES",
        "RF_FX_EURUSD",
        "RF_FX_GBPUSD",
        "RF_GOLD",
        "RF_OIL",
        "RF_US_CREDIT",
    ]

    rows = []
    for factor_id in factor_ids:
        rows.append(
            {
                "risk_factor_id": factor_id,
                "as_of_date": as_of_date,
                "factor_name": factor_id.replace("RF_", ""),
                "factor_value": round(float(rng.normal(1.0, 0.05)), 6),
            }
        )

    return pd.DataFrame(rows)


def build_trades(as_of_date: str, instrument_master: pd.DataFrame, prices: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    books = ["EQ_BOOK_1", "EQ_BOOK_2", "RATES_BOOK_1", "MACRO_BOOK_1"]
    desks = {
        "EQ_BOOK_1": "Equities",
        "EQ_BOOK_2": "Equities",
        "RATES_BOOK_1": "Rates",
        "MACRO_BOOK_1": "Macro",
    }
    traders = ["trader_01", "trader_02", "trader_03", "trader_04"]

    active_instruments = instrument_master[instrument_master["is_active"]]["instrument_id"].tolist()
    price_lookup = prices.set_index("instrument_id")["price"].to_dict()
    product_lookup = instrument_master.set_index("instrument_id")["asset_class"].to_dict()
    currency_lookup = instrument_master.set_index("instrument_id")["currency"].to_dict()

    rows = []
    as_of = pd.to_datetime(as_of_date)

    for idx in range(1, 501):
        instrument_id = rng.choice(active_instruments)
        book = rng.choice(books)
        quantity = int(rng.integers(10, 2500))
        buy_sell = rng.choice(["BUY", "SELL"], p=[0.52, 0.48])
        signed_quantity = quantity if buy_sell == "BUY" else -quantity
        price_noise = float(rng.normal(0, 0.01))
        trade_price = float(price_lookup[instrument_id]) * (1 + price_noise)
        trade_date = as_of - pd.Timedelta(days=int(rng.integers(0, 5)))

        rows.append(
            {
                "trade_id": f"T{idx:06d}",
                "trade_date": trade_date.strftime("%Y-%m-%d"),
                "book": book,
                "desk": desks[book],
                "trader": rng.choice(traders),
                "instrument_id": instrument_id,
                "product_type": product_lookup[instrument_id],
                "buy_sell": buy_sell,
                "quantity": signed_quantity,
                "trade_price": round(trade_price, 4),
                "currency": currency_lookup[instrument_id],
                "source_system": "FO_TRADES",
            }
        )

    trades = pd.DataFrame(rows)

    # Inject duplicate trade ID.
    duplicate_trade = trades.iloc[[10]].copy()
    trades = pd.concat([trades, duplicate_trade], ignore_index=True)

    # Inject missing book.
    trades.loc[25, "book"] = np.nan

    # Inject invalid buy/sell.
    trades.loc[40, "buy_sell"] = "B"

    # Inject invalid currency.
    trades.loc[55, "currency"] = "USX"

    # Inject broken instrument mapping.
    trades.loc[70, "instrument_id"] = "MISSING_SEC_001"
    trades.loc[70, "product_type"] = "Equity"

    # Inject inactive instrument.
    trades.loc[85, "instrument_id"] = "OLD_BOND"
    trades.loc[85, "product_type"] = "Bond"

    # Inject huge trade quantity anomaly.
    trades.loc[120, "quantity"] = 999_999

    return trades


def build_front_office_positions(as_of_date: str, trades: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    valid_trades = trades.dropna(subset=["book", "instrument_id", "quantity"])
    valid_trades = valid_trades[valid_trades["buy_sell"].isin(["BUY", "SELL"])]

    positions = (
        valid_trades.groupby(["book", "instrument_id"], as_index=False)["quantity"].sum()
    )
    positions.insert(0, "as_of_date", as_of_date)

    positions = positions.merge(
        prices[["instrument_id", "price"]],
        on="instrument_id",
        how="left",
    )
    positions["market_value"] = positions["quantity"] * positions["price"]
    positions["market_value"] = positions["market_value"].round(2)
    positions["source_system"] = "FO_POSITIONS"
    positions = positions.drop(columns=["price"])

    return positions


def build_finance_positions(front_office_positions: pd.DataFrame) -> pd.DataFrame:
    finance = front_office_positions.copy()
    finance["source_system"] = "FINANCE_POSITIONS"

    # Inject several reconciliation breaks.
    if len(finance) > 0:
        finance.loc[0, "quantity"] += 350
        finance.loc[0, "market_value"] *= 1.03
    if len(finance) > 5:
        finance.loc[5, "market_value"] *= 0.91
    if len(finance) > 10:
        finance = finance.drop(index=10).reset_index(drop=True)
    if len(finance) > 15:
        finance.loc[15, "quantity"] -= 100

    # Inject a market value outlier.
    if len(finance) > 20:
        finance.loc[20, "market_value"] *= 12

    return finance


def build_regulatory_report(as_of_date: str, finance_positions: pd.DataFrame, instrument_master: pd.DataFrame) -> pd.DataFrame:
    enriched = finance_positions.merge(instrument_master, on="instrument_id", how="left")

    report = (
        enriched.groupby(["as_of_date", "book", "asset_class"], dropna=False, as_index=False)["market_value"]
        .sum()
        .rename(columns={"market_value": "total_market_value"})
    )

    report["total_exposure"] = report["total_market_value"].abs()
    report["reporting_currency"] = "USD"

    # Inject report aggregation breaks.
    if len(report) > 0:
        report.loc[0, "total_market_value"] *= 0.95
    if len(report) > 3:
        report.loc[3, "total_exposure"] *= 1.08

    report["total_market_value"] = report["total_market_value"].round(2)
    report["total_exposure"] = report["total_exposure"].round(2)

    return report


def generate_all_data(
    output_dir: Path = RAW_DATA_DIR,
    as_of_date: str = DEFAULT_AS_OF_DATE,
    seed: int = DEFAULT_RANDOM_SEED,
) -> Dict[str, pd.DataFrame]:
    _ensure_dir(output_dir)

    rng = np.random.default_rng(seed)

    instrument_master = build_instrument_master()
    market_prices = build_market_prices(as_of_date, rng)
    risk_factors = build_risk_factors(as_of_date, rng)
    trades = build_trades(as_of_date, instrument_master, market_prices, rng)
    positions_front_office = build_front_office_positions(as_of_date, trades, market_prices)
    positions_finance = build_finance_positions(positions_front_office)
    regulatory_report = build_regulatory_report(as_of_date, positions_finance, instrument_master)

    datasets = {
        "instrument_master": instrument_master,
        "market_prices": market_prices,
        "risk_factors": risk_factors,
        "trades": trades,
        "positions_front_office": positions_front_office,
        "positions_finance": positions_finance,
        "regulatory_report": regulatory_report,
    }

    for name, df in datasets.items():
        df.to_csv(output_dir / f"{name}.csv", index=False)

    return datasets


if __name__ == "__main__":
    generate_all_data()
    print(f"Synthetic datasets written to {RAW_DATA_DIR}")
