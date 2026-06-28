DROP VIEW IF EXISTS research.equity_adj_eod_v2_clean;

CREATE VIEW research.equity_adj_eod_v2_clean AS

SELECT e.*
FROM research.equity_adj_eod_v2 e

LEFT JOIN research.corporate_action_classifier c
ON e.symbol = c.symbol
AND (
       e.trade_date = c.anomaly_start
    OR e.trade_date = c.anomaly_end
)

WHERE COALESCE(c.final_classification,'KEEP') <> 'REMOVE';
