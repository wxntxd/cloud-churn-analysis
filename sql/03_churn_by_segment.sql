-- отток по сегментам и типу договора за последние 12 месяцев
WITH params AS (
    SELECT DATE '2025-11-01' AS period_start, DATE '2026-11-01' AS period_end
),
base AS (
    -- клиенты, активные на начало периода, и их выручка в первый месяц периода
    SELECT c.client_id, c.segment, c.contract_type, c.churn_month, u.revenue_rub
    FROM read_csv_auto('data/raw/clients.csv') c
    JOIN read_csv_auto('data/raw/monthly_usage.csv') u USING (client_id)
    CROSS JOIN params p
    WHERE u.month = p.period_start
)
SELECT
    segment,
    contract_type,
    COUNT(*)                                                         AS clients_at_start,
    SUM(CASE WHEN churn_month < p.period_end THEN 1 ELSE 0 END)      AS churned,
    ROUND(AVG(CASE WHEN churn_month < p.period_end THEN 1 ELSE 0 END), 3) AS churn_12m,
    SUM(CASE WHEN churn_month < p.period_end THEN revenue_rub ELSE 0 END) AS lost_mrr_rub
FROM base CROSS JOIN params p
GROUP BY segment, contract_type
ORDER BY segment, contract_type;
