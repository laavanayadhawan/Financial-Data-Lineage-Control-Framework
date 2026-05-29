from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
SQL_DIR = PROJECT_ROOT / "sql"

DEFAULT_AS_OF_DATE = "2026-01-31"
DEFAULT_RANDOM_SEED = 42

EXPECTED_SCHEMAS = {
    "trades": [
        "trade_id",
        "trade_date",
        "book",
        "desk",
        "trader",
        "instrument_id",
        "product_type",
        "buy_sell",
        "quantity",
        "trade_price",
        "currency",
        "source_system",
    ],
    "positions_front_office": [
        "as_of_date",
        "book",
        "instrument_id",
        "quantity",
        "market_value",
        "source_system",
    ],
    "positions_finance": [
        "as_of_date",
        "book",
        "instrument_id",
        "quantity",
        "market_value",
        "source_system",
    ],
    "market_prices": [
        "price_date",
        "instrument_id",
        "price",
        "currency",
        "vendor",
        "last_updated_timestamp",
    ],
    "instrument_master": [
        "instrument_id",
        "ticker",
        "asset_class",
        "sector",
        "country",
        "currency",
        "risk_factor_id",
        "is_active",
    ],
    "risk_factors": [
        "risk_factor_id",
        "as_of_date",
        "factor_name",
        "factor_value",
    ],
    "regulatory_report": [
        "as_of_date",
        "book",
        "asset_class",
        "total_market_value",
        "total_exposure",
        "reporting_currency",
    ],
}

REQUIRED_COLUMNS = {
    "trades": ["trade_id", "trade_date", "book", "instrument_id", "buy_sell", "quantity", "trade_price", "currency"],
    "positions_front_office": ["as_of_date", "book", "instrument_id", "quantity", "market_value"],
    "positions_finance": ["as_of_date", "book", "instrument_id", "quantity", "market_value"],
    "market_prices": ["price_date", "instrument_id", "price", "currency", "last_updated_timestamp"],
    "instrument_master": ["instrument_id", "asset_class", "currency", "risk_factor_id", "is_active"],
    "risk_factors": ["risk_factor_id", "as_of_date", "factor_value"],
    "regulatory_report": ["as_of_date", "book", "asset_class", "total_market_value", "reporting_currency"],
}

VALID_CURRENCIES = {"USD", "EUR", "GBP", "JPY", "INR"}
VALID_BUY_SELL = {"BUY", "SELL"}
VALID_PRODUCT_TYPES = {"Equity", "Bond", "FX", "Commodity", "Derivative"}
