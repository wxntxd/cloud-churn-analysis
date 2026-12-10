-- churn rate и MRR по месяцам
WITH active AS (
    SELECT month, COUNT(DISTINCT client_id) AS active_clients, SUM(revenue_rub) AS mrr_rub
    FROM read_csv_auto('data/raw/monthly_usage.csv')
    GROUP BY month
),
churned AS (
    SELECT churn_month AS month, COUNT(*) AS churned_clients
    FROM read_csv_auto('data/raw/clients.csv')
    WHERE churn_month IS NOT NULL
    GROUP BY churn_month
)
SELECT
    a.month,
    a.active_clients,
    COALESCE(c.churned_clients, 0)                                   AS churned_clients,
    ROUND(COALESCE(c.churned_clients, 0) / a.active_clients, 4)      AS churn_rate,
    a.mrr_rub
FROM active a
LEFT JOIN churned c USING (month)
WHERE a.month >= DATE '2024-01-01'   -- первый год мало клиентов, доли шумные
  AND a.month < (SELECT MAX(month) FROM active)  -- в последнем месяце уходы еще не зафиксированы
ORDER BY a.month;
