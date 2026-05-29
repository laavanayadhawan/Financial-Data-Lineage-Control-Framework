-- Example source-to-report aggregation.

SELECT
    p.as_of_date,
    p.book,
    im.asset_class,
    SUM(p.market_value) AS total_market_value,
    SUM(ABS(p.market_value)) AS total_exposure,
    'USD' AS reporting_currency
FROM positions_finance p
LEFT JOIN instrument_master im
    ON p.instrument_id = im.instrument_id
GROUP BY p.as_of_date, p.book, im.asset_class;
