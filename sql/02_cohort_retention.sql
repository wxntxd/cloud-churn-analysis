-- Когортный анализ: какая доля клиентов, подключившихся в квартал X,
-- еще пользуется облаком через N месяцев после подключения.
-- берем только клиентов, у которых с подключения прошло >= N месяцев
WITH usage AS (
    SELECT client_id, month FROM read_csv_auto('data/raw/monthly_usage.csv')
),
last_month AS (
    SELECT MAX(month) AS last_month FROM usage
),
eligible AS (
    SELECT
        c.client_id,
        DATE_TRUNC('quarter', c.signup_month) AS cohort,
        c.signup_month,
        n.months_since_signup
    FROM read_csv_auto('data/raw/clients.csv') c
    CROSS JOIN (VALUES (0), (3), (6), (9), (12), (18), (24)) AS n(months_since_signup)
    CROSS JOIN last_month l
    WHERE c.signup_month + INTERVAL (n.months_since_signup) MONTH <= l.last_month
)
SELECT
    e.cohort,
    e.months_since_signup,
    COUNT(*)                                     AS clients_eligible,
    ROUND(AVG(CASE WHEN u.client_id IS NOT NULL THEN 1 ELSE 0 END), 4) AS retention
FROM eligible e
LEFT JOIN usage u
       ON u.client_id = e.client_id
      AND u.month = e.signup_month + INTERVAL (e.months_since_signup) MONTH
GROUP BY e.cohort, e.months_since_signup
ORDER BY e.cohort, e.months_since_signup;
