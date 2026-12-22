"""策略对比 / 解释 / 演示重置（SQLite 内存库）。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application import TakeawayApplication
from app.config import AppSettings
from app.models import Base
from app.models.order import Order
from app.services.seed_service import SeedService


def _client(*, auto_dispatch: bool = False) -> tuple[TestClient, object]:
    settings = AppSettings(
        database_url="sqlite://",
        database_echo=False,
        auto_dispatch=auto_dispatch,
        dispatch_default_mode="rules",
    )
    wrapper = TakeawayApplication(settings)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    wrapper.database._engine = engine
    wrapper.database._session_factory = factory
    with factory() as session:
        SeedService(session).ensure_demo_data()
    return TestClient(wrapper.app), wrapper.database


def test_compare_explains_alternatives_without_writing() -> None:
    client, _ = _client()
    before = client.get("/api/orders/pending-pool")
    assert before.status_code == 200
    pending_before = before.json()
    assert len(pending_before) >= 2

    compared = client.post("/api/dispatch/compare")
    assert compared.status_code == 200
    body = compared.json()
    assert body["applied"] is False
    assert body["source"] == "api_plan"
    assert body["pending_count"] == len(pending_before)
    assert "不是三层" in body["relationship"]
    assert "规则保底内部" in body["relationship"]

    names = {row["strategy"] for row in body["strategies"]}
    assert names == {"greedy", "rules", "ga"}
    for row in body["strategies"]:
        assert row["explanation"]
        assert row["assigned"] == len(pending_before)
        assert len(row["assignments"]) == len(pending_before)
        for item in row["assignments"]:
            assert item["reason"]
            assert item["rider_name"]
            assert item["order_no"]
        if row["strategy"] == "rules":
            assert all(item["branch"] for item in row["assignments"])
            assert "优先级" in row["explanation"]
            assert "同店拼单" in row["explanation"]
            assert any(
                name in note
                for note in row["notes"]
                for name in ("临近超时", "同店拼单", "负载均衡")
            )
        if row["strategy"] == "greedy":
            assert all(item["branch"] == "greedy_nearest" for item in row["assignments"])
            assert all("骑手抢单" in note for note in row["notes"])
        if row["strategy"] == "ga":
            assert all(item["branch"] == "ga" for item in row["assignments"])
            assert all("遗传调度" in note for note in row["notes"])
        joined = "\n".join(row["notes"])
        assert "batch_merchant" not in joined
        assert "load_balance" not in joined
        assert "greedy_nearest" not in joined

    after = client.get("/api/orders/pending-pool")
    assert {item["id"] for item in after.json()} == {item["id"] for item in pending_before}

    status = client.get("/api/dispatch/status")
    assert status.status_code == 200
    assert status.json()["pending_dispatch"] == len(pending_before)
    assert status.json()["last_applied_mode"] is None


def test_run_applies_one_strategy_and_records_mode() -> None:
    client, _ = _client()
    ran = client.post("/api/dispatch/run", json={"mode": "greedy", "apply": True})
    assert ran.status_code == 200
    assert ran.json()["applied"] is True
    assert ran.json()["assigned"] >= 1
    assert ran.json()["strategy"] == "greedy"

    status = client.get("/api/dispatch/status")
    assert status.json()["last_applied_mode"] == "greedy"
    assert status.json()["last_applied_name"] == "骑手抢单"
    assert status.json()["pending_dispatch"] == 0


def test_dispatch_keeps_multipoint_seed_route() -> None:
    client, database = _client()
    pending = client.get("/api/orders/pending-pool").json()
    seed = next(item for item in pending if item["order_no"] == "1029")
    assert seed["route_points"] is not None
    assert len(seed["route_points"]) >= 3
    original = seed["route_points"]

    ran = client.post("/api/dispatch/run", json={"mode": "rules", "apply": True})
    assert ran.status_code == 200
    assert ran.json()["assigned"] >= 1

    with database.session_factory() as session:
        order = session.scalars(select(Order).where(Order.order_no == "1029")).one()
        assert order.route_points == original


def test_accept_holds_pending_until_strategy_run() -> None:
    client, _ = _client()
    created = client.post(
        "/api/orders",
        json={
            "items_summary": "实验待派",
            "merchant_id": 2,
            "dropoff_address": "时代中心 A 座",
            "dropoff_x": 702,
            "dropoff_y": 302,
        },
    )
    assert created.status_code == 201
    order_id = created.json()["id"]
    accepted = client.post(
        f"/api/orders/{order_id}/accept",
        json={"estimated_prep_minutes": 12, "auto_dispatch": False},
    )
    assert accepted.status_code == 200
    body = accepted.json()
    assert body["status"] == "pending_dispatch"
    assert body["rider_id"] is None
    assert body["dispatch_assigned"] == 0

    compared = client.post("/api/dispatch/compare")
    assert compared.status_code == 200
    rules = next(row for row in compared.json()["strategies"] if row["strategy"] == "rules")
    match = next(item for item in rules["assignments"] if item["order_id"] == order_id)
    assert match["reason"]
    assert match["branch"] in {"urgent", "batch_merchant", "load_balance"}


def test_demo_reset_requires_confirm_and_restores_pending() -> None:
    client, _ = _client()
    denied = client.post("/api/demo/reset", json={"confirm": False})
    assert denied.status_code == 400
    still = client.get("/api/orders")
    assert any(item["order_no"] == "1028" for item in still.json())

    client.post("/api/dispatch/run", json={"mode": "rules", "apply": True})
    empty = client.get("/api/orders/pending-pool")
    assert empty.json() == []

    reset = client.post("/api/demo/reset", json={"confirm": True})
    assert reset.status_code == 200
    body = reset.json()
    assert body["pending_dispatch"] >= 2
    assert body["orders"] >= 8

    pending = client.get("/api/orders/pending-pool").json()
    assert {item["order_no"] for item in pending} >= {"1029", "1032"}
    route_1033 = next(
        item for item in client.get("/api/orders").json() if item["order_no"] == "1033"
    )
    assert len(route_1033["route_points"]) >= 3
    assert route_1033["distance_km"] == 2.3

    status = client.get("/api/dispatch/status")
    assert status.json()["last_applied_mode"] is None
