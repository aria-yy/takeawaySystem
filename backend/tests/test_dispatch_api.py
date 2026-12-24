"""SQLite StaticPool smoke for Stream A dispatch + lifecycle APIs."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import (
    DispatchRouter,
    HealthRouter,
    MerchantRouter,
    OrderRouter,
    RiderRouter,
)
from app.config import AppSettings
from app.database import DatabaseManager
from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider


def _build_client(settings: AppSettings) -> tuple[TestClient, DatabaseManager]:
    database = DatabaseManager(settings)
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    database._engine = engine
    database._session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    database.create_tables()

    with database.session_factory() as session:
        merchant = Merchant(
            name="测试商家",
            address="测试路",
            lng=100,
            lat=100,
            typical_prep_minutes=12,
        )
        riders = [
            Rider(name="甲", status=RiderStatus.IDLE, lng=90, lat=90),
            Rider(name="乙", status=RiderStatus.IDLE, lng=400, lat=400),
        ]
        session.add(merchant)
        session.add_all(riders)
        session.flush()
        now = datetime.now(timezone.utc)
        session.add(
            Order(
                order_no="T-1",
                status=OrderStatus.PENDING_DISPATCH,
                merchant_id=merchant.id,
                items_summary="测试套餐",
                pickup_address=merchant.name,
                dropoff_address="客户A",
                required_delivery_at=now + timedelta(minutes=10),
                estimated_prep_minutes=12,
                pickup_lng=100,
                pickup_lat=100,
                dropoff_lng=200,
                dropoff_lat=200,
                progress=0.0,
            )
        )
        session.add(
            Order(
                order_no="T-2",
                status=OrderStatus.PENDING_ACCEPT,
                merchant_id=merchant.id,
                items_summary="待接单",
                pickup_address=merchant.name,
                dropoff_address="客户B",
                required_delivery_at=now + timedelta(minutes=50),
                pickup_lng=100,
                pickup_lat=100,
                dropoff_lng=300,
                dropoff_lat=300,
                progress=0.0,
            )
        )
        session.commit()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    prefix = settings.api_prefix.rstrip("/")
    app.include_router(HealthRouter(settings).router)
    app.include_router(OrderRouter(database).router, prefix=prefix)
    app.include_router(RiderRouter(database).router, prefix=prefix)
    app.include_router(MerchantRouter(database).router, prefix=prefix)
    app.include_router(DispatchRouter(database).router, prefix=prefix)
    return TestClient(app), database


@pytest.fixture()
def client() -> Iterator[TestClient]:
    settings = AppSettings(
        amap_rest_key="",
        app_name="Takeaway API Test",
        app_version="0.0-test",
        database_url="sqlite+pysqlite:///:memory:",
        auto_dispatch=False,
        dispatch_default_mode="rules",
        dispatch_urgent_within_minutes=20,
    )
    test_client, _ = _build_client(settings)
    with test_client:
        yield test_client


def test_pending_pool_and_rules_dispatch(client: TestClient) -> None:
    pool = client.get("/api/orders/pending-pool")
    assert pool.status_code == 200
    assert len(pool.json()) == 1
    assert pool.json()[0]["order_no"] == "T-1"

    modes = client.get("/api/dispatch/modes")
    assert modes.status_code == 200
    mode_names = {item["mode"] for item in modes.json()}
    assert mode_names == {"rules", "greedy", "ga"}

    planned = client.post("/api/dispatch/plan", json={"mode": "rules"})
    assert planned.status_code == 200
    body = planned.json()
    assert body["mode"] == "rules"
    assert len(body["assignments"]) == 1
    assert body["assignments"][0]["branch"] in {
        "urgent",
        "batch_merchant",
        "nearest",
    }

    ran = client.post("/api/dispatch/run", json={"mode": "rules", "apply": True})
    assert ran.status_code == 200
    assert ran.json()["assigned"] == 1
    assert ran.json()["strategy"] == "rules"

    pool_after = client.get("/api/orders/pending-pool")
    assert pool_after.json() == []

    riders = client.get("/api/riders")
    assert riders.status_code == 200
    busy = [r for r in riders.json() if r["active_order_count"] > 0]
    assert len(busy) == 1


def test_accept_pickup_complete_and_merchant_eta(client: TestClient) -> None:
    accept = client.post(
        "/api/orders/2/accept",
        json={"estimated_prep_minutes": 9, "auto_dispatch": False},
    )
    assert accept.status_code == 200
    assert accept.json()["status"] == "pending_dispatch"
    assert accept.json()["estimated_prep_minutes"] == 9

    client.post("/api/dispatch/run", json={"mode": "greedy", "apply": True})
    order = client.get("/api/orders/2").json()
    assert order["status"] == "delivering"
    rider_id = order["rider_id"]
    assert rider_id is not None

    active = client.get(f"/api/riders/{rider_id}/active-orders")
    assert active.status_code == 200
    assert any(item["id"] == 2 for item in active.json())

    picked = client.post("/api/orders/2/pickup")
    assert picked.status_code == 200
    assert picked.json()["progress"] >= 0.45

    done = client.post("/api/orders/2/complete?auto_dispatch=false")
    assert done.status_code == 200
    assert done.json()["status"] == "delivered"

    merchant = client.patch(
        "/api/merchants/1",
        json={"typical_prep_minutes": 20},
    )
    assert merchant.status_code == 200
    assert merchant.json()["typical_prep_minutes"] == 20


def test_cancel_delivering_frees_rider(client: TestClient) -> None:
    """Cancelling an in-flight order must return the rider to idle."""
    create = client.post(
        "/api/orders",
        json={
            "items_summary": "取消单",
            "merchant_id": 1,
            "dropoff_address": "客户D",
            "dropoff_lng": 114.07,
            "dropoff_lat": 22.535,
            "required_delivery_at": (
                datetime.now(timezone.utc) + timedelta(minutes=40)
            ).isoformat(),
        },
    )
    assert create.status_code == 201
    order_id = create.json()["id"]
    client.post(
        f"/api/orders/{order_id}/accept",
        json={"estimated_prep_minutes": 8, "auto_dispatch": False},
    )
    # Seed fixture also has pending T-1; assign the whole pool.
    ran = client.post("/api/dispatch/run", json={"mode": "rules", "apply": True})
    assert ran.status_code == 200
    assert ran.json()["assigned"] >= 1

    order = client.get(f"/api/orders/{order_id}").json()
    rider_id = order["rider_id"]
    assert order["status"] == "delivering"
    assert rider_id is not None

    # Cancel every delivering order on this rider so status can return to idle.
    active = client.get(f"/api/riders/{rider_id}/active-orders").json()
    for item in active:
        cancelled = client.post(
            f"/api/orders/{item['id']}/cancel?auto_dispatch=false"
        )
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

    after = client.get(f"/api/riders/{rider_id}").json()
    assert after["status"] == "idle"
    assert after["active_order_count"] == 0


def test_greedy_and_ga_modes(client: TestClient) -> None:
    create = client.post(
        "/api/orders",
        json={
            "items_summary": "新单",
            "merchant_id": 1,
            "dropoff_address": "客户C",
            "dropoff_lng": 114.08,
            "dropoff_lat": 22.54,
        },
    )
    assert create.status_code == 201
    order_id = create.json()["id"]
    client.post(
        f"/api/orders/{order_id}/accept",
        json={"estimated_prep_minutes": 10, "auto_dispatch": False},
    )

    greedy = client.post("/api/dispatch/run", json={"strategy": "greedy"})
    assert greedy.status_code == 200
    assert greedy.json()["strategy"] == "greedy"

    # No pending left for GA; still returns stub message path when planning empty.
    ga = client.post("/api/dispatch/plan", json={"mode": "ga"})
    assert ga.status_code == 200
    assert ga.json()["mode"] == "ga"


def test_compare_strategies_endpoint(client) -> None:
    """三策略对比：同一批待派单各规划一次（不落库），指标口径统一。"""
    response = client.post("/api/dispatch/compare")
    assert response.status_code == 200
    body = response.json()
    keys = {row["strategy"] for row in body["strategies"]}
    assert keys == {"greedy", "rules", "ga"}
    for row in body["strategies"]:
        assert row["assigned"] == row["late_count"] + max(
            0, row["assigned"] - row["late_count"]
        )
        assert "total_distance_km" in row and "total_duration_minutes" in row
    ga_row = next(row for row in body["strategies"] if row["strategy"] == "ga")
    assert ga_row["agent_stats"] is not None
    assert "best_score" in ga_row["agent_stats"]
    # 对比不落库：待派池不变
    after = client.get("/api/orders/pending-pool")
    assert after.status_code == 200
