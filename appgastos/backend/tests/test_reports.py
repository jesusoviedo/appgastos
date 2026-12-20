import datetime as dt

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Category, Expense, Income
from app.seed import seed_demo_data


def _add(session: Session, day: str, amount: int, category: str, recurring: bool = False) -> None:
    category_id = session.exec(select(Category.id).where(Category.name == category)).one()
    session.add(
        Expense(
            amount=amount,
            date=dt.date.fromisoformat(day),
            description=category,
            category_id=category_id,
            is_recurring=recurring,
        )
    )


def _income(session: Session, day: str, amount: int) -> None:
    session.add(Income(amount=amount, date=dt.date.fromisoformat(day), description="Salario"))


def test_monthly_report_with_comparisons(client: TestClient, session: Session) -> None:
    _income(session, "2026-05-01", 10_000_000)
    _add(session, "2026-05-05", 3_000_000, "Vivienda", recurring=True)
    _add(session, "2026-05-10", 1_000_000, "Supermercado")
    _income(session, "2026-04-01", 8_000_000)
    _add(session, "2026-04-05", 2_000_000, "Vivienda", recurring=True)
    _add(session, "2025-05-12", 500_000, "Supermercado")
    session.commit()

    report = client.get("/api/reports/monthly", params={"month": "2026-05"}).json()
    totals = report["totals"]
    assert totals["income"] == 10_000_000
    assert totals["expense"] == 4_000_000
    assert totals["balance"] == 6_000_000
    assert totals["recurring_expense"] == 3_000_000
    assert totals["variable_expense"] == 1_000_000
    assert totals["savings_rate"] == 60

    previous = report["comparisons"]["previous"]
    assert previous["period"] == "2026-04"
    assert previous["delta"]["expense"] == 2_000_000
    assert previous["delta_pct"]["expense"] == 100

    last_year = report["comparisons"]["same_month_last_year"]
    assert last_year["period"] == "2025-05"
    assert last_year["totals"]["expense"] == 500_000
    assert last_year["delta_pct"]["income"] is None  # sin ingresos el año anterior

    by_category = {c["name"]: c for c in report["by_category"]}
    assert by_category["Vivienda"]["share"] == 75
    assert by_category["Supermercado"]["same_month_last_year"] == 500_000
    assert by_category["Supermercado"]["delta_pct_last_year"] == 100


def test_monthly_report_empty_month(client: TestClient) -> None:
    report = client.get("/api/reports/monthly", params={"month": "2020-01"}).json()
    assert report["totals"]["expense"] == 0
    assert report["totals"]["savings_rate"] is None
    assert report["by_category"] == []


def test_yearly_report(client: TestClient, session: Session) -> None:
    _add(session, "2025-03-01", 100, "Ropa")
    _add(session, "2026-03-01", 300, "Ropa")
    _add(session, "2026-07-01", 100, "Ropa")
    session.commit()

    report = client.get("/api/reports/yearly", params={"year": 2026}).json()
    assert len(report["months"]) == 12
    assert report["totals"]["expense"] == 400
    assert report["comparison"]["totals"]["expense"] == 100
    assert report["comparison"]["delta_pct"]["expense"] == 300
    assert report["months"][2]["previous_year_expense"] == 100
    ropa = report["by_category"][0]
    assert ropa["monthly"][2] == 300 and ropa["monthly"][6] == 100
    assert ropa["previous_year"] == 100


def test_compare_and_trend(client: TestClient, session: Session) -> None:
    _add(session, "2026-01-10", 200, "Salud")
    _add(session, "2026-03-10", 500, "Salud")
    session.commit()

    compared = client.get(
        "/api/reports/compare", params={"period": "2026-03", "base": "2026-01"}
    ).json()
    assert compared["comparison"]["delta"]["expense"] == 300
    assert compared["by_category"][0]["delta_pct"] == 150

    series = client.get("/api/reports/trend", params={"month": "2026-03", "months": 3}).json()
    assert [p["period"] for p in series] == ["2026-01", "2026-02", "2026-03"]
    assert [p["expense"] for p in series] == [200, 0, 500]


def test_projection_without_data(client: TestClient) -> None:
    result = client.get("/api/reports/projection", params={"months": 3, "start": "2026-01"}).json()
    assert result["model"] == "Sin datos"
    assert len(result["forecast"]) == 3
    assert all(item["expense"] == 0 for item in result["forecast"])


def test_projection_short_history_uses_average(client: TestClient, session: Session) -> None:
    for month, amount in (("01", 100), ("02", 200), ("03", 300)):
        _add(session, f"2026-{month}-10", amount, "Supermercado")
        _add(session, f"2026-{month}-05", 1000, "Vivienda", recurring=True)
    session.commit()

    result = client.get("/api/reports/projection", params={"months": 2, "start": "2026-04"}).json()
    assert result["model"].startswith("Promedio")
    first = result["forecast"][0]
    assert first["period"] == "2026-04"
    assert first["recurring"] == 1000
    assert first["variable"] == 200
    assert first["expense"] == 1200


def test_projection_with_long_history(client: TestClient, session: Session) -> None:
    seed_demo_data(session, months=30, today=dt.date(2026, 6, 30))
    result = client.get("/api/reports/projection", params={"months": 12, "start": "2026-07"}).json()
    assert result["model"].startswith("Holt-Winters")
    assert result["history_months_used"] == 30
    assert len(result["forecast"]) == 12
    for item in result["forecast"]:
        assert item["lower"] <= item["expense"] <= item["upper"]
        assert item["expense"] > 0
    summary = result["summary"]
    assert round(summary["total_income"] - summary["total_expense"], 2) == summary["total_balance"]
    assert result["by_category"]
