-- Example transformation: aggregate trade-level data into front-office positions.

SELECT
    trade_date AS as_of_date,
    book,
    instrument_id,
    SUM(quantity) AS quantity,
    SUM(quantity * trade_price) AS market_value,
    'FO_POSITIONS' AS source_system
FROM trades
WHERE buy_sell IN ('BUY', 'SELL')
GROUP BY trade_date, book, instrument_id;
