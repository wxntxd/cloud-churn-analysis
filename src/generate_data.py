"""
Генерация синтетических данных по клиентам облака.
Запуск: python src/generate_data.py  (файлы сохраняются в data/raw)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = pd.Timestamp("2023-01-01")
END = pd.Timestamp("2026-11-01")  # последний полный месяц наблюдения
N_CLIENTS = 3000
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

SEGMENTS = {
    # share - доля клиентов, vcpu - потребление в месяц, base_hazard - вероятность ухода в месяц
    "SMB": dict(share=0.65, vcpu=12_000, base_hazard=0.014),
    "Mid-market": dict(share=0.27, vcpu=90_000, base_hazard=0.008),
    "Enterprise": dict(share=0.08, vcpu=600_000, base_hazard=0.004),
}
INDUSTRIES = ["Ритейл", "Финтех", "Геймдев", "Медиа", "EdTech", "Логистика"]
INDUSTRY_RISK = {"Ритейл": 1.0, "Финтех": 0.8, "Геймдев": 1.35, "Медиа": 1.1, "EdTech": 1.2, "Логистика": 0.9}
REGIONS = ["Москва", "Санкт-Петербург", "Екатеринбург", "Новосибирск", "Казань", "Другие"]
SERVICES = ["Compute", "Object Storage", "Managed PostgreSQL", "Managed Kubernetes", "CDN"]
TICKET_CATEGORIES = ["Биллинг", "Производительность", "Недоступность", "Консультация"]

PRICE_VCPU_HOUR = 1.6  # ₽
PRICE_STORAGE_TB = 2_400  # ₽ за ТБ в месяц
PRICE_MANAGED = {"Managed PostgreSQL": 18_000, "Managed Kubernetes": 25_000, "CDN": 9_000}


def month_range(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq="MS")


def generate(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    months = month_range(START, END)

    clients, usage, tickets = [], [], []
    ticket_id = 0

    seg_names = list(SEGMENTS)
    seg_probs = [SEGMENTS[s]["share"] for s in seg_names]

    for client_id in range(1, N_CLIENTS + 1):
        segment = rng.choice(seg_names, p=seg_probs)
        cfg = SEGMENTS[segment]
        industry = rng.choice(INDUSTRIES)
        region = rng.choice(REGIONS, p=[0.45, 0.17, 0.08, 0.07, 0.07, 0.16])
        # приток клиентов растет со временем
        signup_idx = int(min(len(months) - 2, rng.beta(1.3, 1.0) * (len(months) - 1)))
        signup = months[signup_idx]
        p_annual = {"SMB": 0.25, "Mid-market": 0.55, "Enterprise": 0.85}[segment]
        contract = "Годовой" if rng.random() < p_annual else "Pay-as-you-go"

        # Compute есть у всех
        extra_p = {"SMB": 0.25, "Mid-market": 0.45, "Enterprise": 0.65}[segment]
        services = ["Compute"] + [s for s in SERVICES[1:] if rng.random() < extra_p]

        base_vcpu = cfg["vcpu"] * rng.lognormal(0, 0.5)
        base_storage = base_vcpu / 8_000 * rng.lognormal(0, 0.4)
        growth = rng.normal(0.015, 0.01)  # средний рост потребления в месяц

        frustration = 0.0  # накопленное недовольство поддержкой
        churn_month = None
        decline = 1.0
        migration_left = None  # сколько месяцев до ухода (если решил уйти)

        for i, month in enumerate(months[signup_idx:]):
            tenure = i
            # тикеты в поддержку
            ticket_rate = 0.25 + 0.15 * len(services) + (0.6 if frustration > 1.5 else 0)
            for _ in range(rng.poisson(ticket_rate)):
                ticket_id += 1
                category = rng.choice(TICKET_CATEGORIES, p=[0.25, 0.3, 0.15, 0.3])
                slow = rng.random() < (0.12 if segment == "Enterprise" else 0.22)
                resolution_h = float(rng.lognormal(np.log(60 if slow else 8), 0.5))
                csat_center = 4.4 - (1.8 if slow else 0) - (0.8 if category == "Недоступность" else 0)
                csat = int(np.clip(np.round(rng.normal(csat_center, 0.8)), 1, 5))
                if csat <= 2 or resolution_h > 48:
                    frustration += 1.0
                tickets.append(
                    dict(
                        ticket_id=ticket_id,
                        client_id=client_id,
                        created_at=month + pd.Timedelta(days=int(rng.integers(0, 28))),
                        category=category,
                        resolution_hours=round(resolution_h, 1),
                        csat=csat,
                    )
                )
            frustration *= 0.85  # недовольство со временем забывается

            # потребление и выручка
            if migration_left is not None:
                decline *= rng.uniform(0.55, 0.8)  # клиент переносит нагрузку к другому провайдеру
            season = 1 + 0.08 * np.sin(2 * np.pi * (month.month - 3) / 12)
            vcpu = base_vcpu * (1 + growth) ** tenure * season * decline * rng.lognormal(0, 0.1)
            storage = base_storage * (1 + growth) ** tenure * rng.lognormal(0, 0.05)
            revenue = vcpu * PRICE_VCPU_HOUR + storage * PRICE_STORAGE_TB
            revenue += sum(PRICE_MANAGED.get(s, 0) for s in services)
            if contract == "Годовой":
                revenue *= 0.85  # скидка за годовой договор
            usage.append(
                dict(
                    client_id=client_id,
                    month=month,
                    vcpu_hours=round(vcpu),
                    storage_tb=round(storage, 2),
                    services_count=len(services),
                    revenue_rub=round(revenue),
                )
            )

            # иногда клиент подключает новый сервис
            if len(services) < len(SERVICES) and rng.random() < 0.015:
                services.append(rng.choice([s for s in SERVICES if s not in services]))

            # уход: часть клиентов уходит сразу, остальные 1-3 месяца уменьшают потребление
            if migration_left is None:
                hazard = cfg["base_hazard"] * INDUSTRY_RISK[industry]
                hazard *= 1.8 if contract == "Pay-as-you-go" else 0.6
                hazard *= {1: 1.7, 2: 1.0, 3: 0.7}.get(len(services), 0.5)
                hazard *= 2.0 if tenure < 4 else 1.0  # неудачный онбординг
                hazard *= 1 + 2.5 * min(frustration, 3)
                if rng.random() < hazard:
                    migration_left = 0 if rng.random() < 0.35 else int(rng.integers(1, 4))
            elif migration_left > 0:
                migration_left -= 1
            if migration_left == 0 and month < END:
                churn_month = month
                break

        clients.append(
            dict(
                client_id=client_id,
                signup_month=signup,
                segment=segment,
                industry=industry,
                region=region,
                contract_type=contract,
                churn_month=churn_month,
            )
        )

    clients_df = pd.DataFrame(clients)
    usage_df = pd.DataFrame(usage)
    tickets_df = pd.DataFrame(tickets)
    return {"clients": clients_df, "monthly_usage": usage_df, "support_tickets": tickets_df}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tables = generate()
    for name, df in tables.items():
        path = OUT_DIR / f"{name}.csv"
        df.to_csv(path, index=False, date_format="%Y-%m-%d")
        print(f"{name:16s} {len(df):>7,} строк -> {path.relative_to(OUT_DIR.parents[1])}")
    churned = tables["clients"]["churn_month"].notna().mean()
    print(f"Доля ушедших клиентов за весь период: {churned:.1%}")


if __name__ == "__main__":
    main()
