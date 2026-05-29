-- Example source-table definitions for the Financial Data Lineage & Control Framework.
-- The Python pipeline loads CSVs directly into SQL, but this file documents the expected model.

CREATE TABLE IF NOT EXISTS trades (
    trade_id TEXT,
    trade_date DATE,
    book TEXT,
    desk TEXT,
    trader TEXT,
    instrument_id TEXT,
    product_type TEXT,
    buy_sell TEXT,
    quantity DOUBLE,
    trade_price DOUBLE,
    currency TEXT,
    source_system TEXT
);

CREATE TABLE IF NOT EXISTS positions_front_office (
    as_of_date DATE,
    book TEXT,
    instrument_id TEXT,
    quantity DOUBLE,
    market_value DOUBLE,
    source_system TEXT
);

CREATE TABLE IF NOT EXISTS positions_finance (
    as_of_date DATE,
    book TEXT,
    instrument_id TEXT,
    quantity DOUBLE,
    market_value DOUBLE,
    source_system TEXT
);

CREATE TABLE IF NOT EXISTS market_prices (
    price_date DATE,
    instrument_id TEXT,
    price DOUBLE,
    currency TEXT,
    vendor TEXT,
    last_updated_timestamp TIMESTAMP
);

CREATE TABLE IF NOT EXISTS instrument_master (
    instrument_id TEXT,
    ticker TEXT,
    asset_class TEXT,
    sector TEXT,
    country TEXT,
    currency TEXT,
    risk_factor_id TEXT,
    is_active BOOLEAN
);

CREATE TABLE IF NOT EXISTS regulatory_report (
    as_of_date DATE,
    book TEXT,
    asset_class TEXT,
    total_market_value DOUBLE,
    total_exposure DOUBLE,
    reporting_currency TEXT
);
