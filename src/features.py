"""
Признаки для модели оттока.
На дату T берем активных клиентов, признаки считаем только по данным до T,
таргет - ушел ли клиент в следующие 3 месяца.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HORIZON = 3  # прогнозируем уход в ближайшие 3 месяца
ROOT = Path(__file__).resolve().parents[1]

CATEGORICAL = ["segment", "industry", "contract_type"]
NUMERIC = [
    "tenure_months",
    "services_count",
    "log_revenue",
    "usage_trend",
    "tickets_90d",
    "bad_tickets_90d",
    "bad_tickets_30d",
    "usage_change_1m",
    "avg_csat_90d",
    "max_resolution_h_90d",
]


def load_raw(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    raw = root / "data" / "raw"
    clients = pd.read_csv(raw / "clients.csv", parse_dates=["signup_month", "churn_month"])
    usage = pd.read_csv(raw / "monthly_usage.csv", parse_dates=["month"])
    tickets = pd.read_csv(raw / "support_tickets.csv", parse_dates=["created_at"])
    return clients, usage, tickets


def build_snapshot(
    clients: pd.DataFrame,
    usage: pd.DataFrame,
    tickets: pd.DataFrame,
    snapshot: pd.Timestamp,
    horizon: int = HORIZON,
) -> pd.DataFrame:
    snapshot = pd.Timestamp(snapshot)
    active = clients[
        (clients["signup_month"] < snapshot)
        & (clients["churn_month"].isna() | (clients["churn_month"] >= snapshot))
    ].copy()

    hist = usage[(usage["month"] < snapshot) & usage["client_id"].isin(active["client_id"])]
    hist = hist.sort_values(["client_id", "month"])

    last = hist.groupby("client_id").tail(1).set_index("client_id")
    recent = hist[hist["month"] >= snapshot - pd.DateOffset(months=2)]
    earlier = hist[
        (hist["month"] >= snapshot - pd.DateOffset(months=5))
        & (hist["month"] < snapshot - pd.DateOffset(months=2))
    ]
    trend = recent.groupby("client_id")["vcpu_hours"].mean() / earlier.groupby("client_id")["vcpu_hours"].mean()

    t90 = tickets[
        (tickets["created_at"] < snapshot)
        & (tickets["created_at"] >= snapshot - pd.Timedelta(days=90))
    ].copy()
    t90["bad"] = (t90["csat"] <= 2) | (t90["resolution_hours"] > 48)
    t90["bad_30d"] = t90["bad"] & (t90["created_at"] >= snapshot - pd.Timedelta(days=30))
    tagg = t90.groupby("client_id").agg(
        tickets_90d=("ticket_id", "count"),
        bad_tickets_90d=("bad", "sum"),
        bad_tickets_30d=("bad_30d", "sum"),
        avg_csat_90d=("csat", "mean"),
        max_resolution_h_90d=("resolution_hours", "max"),
    )

    df = active.set_index("client_id")[["segment", "industry", "region", "contract_type", "signup_month", "churn_month"]]
    df["snapshot"] = snapshot
    df["tenure_months"] = (
        (snapshot.year - df["signup_month"].dt.year) * 12 + (snapshot.month - df["signup_month"].dt.month)
    )
    df["services_count"] = last["services_count"]
    df["revenue_last_rub"] = last["revenue_rub"]
    df["log_revenue"] = np.log1p(last["revenue_rub"])
    # если истории мало, считаем что тренда нет
    df["usage_trend"] = trend.clip(0, 3).reindex(df.index).fillna(1.0)
    # последний месяц / среднее за 3 предыдущих
    last1 = hist[hist["month"] == snapshot - pd.DateOffset(months=1)].set_index("client_id")["vcpu_hours"]
    prev3 = hist[
        (hist["month"] >= snapshot - pd.DateOffset(months=4))
        & (hist["month"] < snapshot - pd.DateOffset(months=1))
    ].groupby("client_id")["vcpu_hours"].mean()
    df["usage_change_1m"] = (last1 / prev3).clip(0, 3).reindex(df.index).fillna(1.0)
    df = df.join(tagg)
    counts = ["tickets_90d", "bad_tickets_90d", "bad_tickets_30d"]
    df[counts] = df[counts].fillna(0)
    # если тикетов не было
    df["avg_csat_90d"] = df["avg_csat_90d"].fillna(tickets["csat"].mean())
    df["max_resolution_h_90d"] = df["max_resolution_h_90d"].fillna(0)

    window_end = snapshot + pd.DateOffset(months=horizon)
    df["churn_next_3m"] = (df["churn_month"].notna() & (df["churn_month"] < window_end)).astype(int)
    return df.drop(columns=["signup_month", "churn_month"]).reset_index()


def build_dataset(
    clients: pd.DataFrame,
    usage: pd.DataFrame,
    tickets: pd.DataFrame,
    snapshots: list[pd.Timestamp],
) -> pd.DataFrame:
    return pd.concat([build_snapshot(clients, usage, tickets, s) for s in snapshots], ignore_index=True)
