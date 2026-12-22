"""Simulation REST API 冒烟（SQLite 内存库，不依赖 Postgres）。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application import TakeawayApplication
from app.config import AppSettings
from app.models import Base


def _client() -> TestClient:
    settings = AppSettings(database_url="sqlite://", database_echo=False, amap_rest_key="")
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
    return TestClient(wrapper.app)


def _order_fingerprint(order: dict) -> tuple:
    return (
        order["order_no"],
        order["items_summary"],
        order["dropoff_address"],
        order["dropoff_lng"],
        order["dropoff_lat"],
        order["required_delivery_at"],
        order["status"],
        order["progress"],
        order.get("estimated_prep_minutes"),
        order.get("route_points"),
    )


def test_simulation_api_map_seed_generate_place() -> None:
    client = _client()

    health = client.get("/health")
    assert health.status_code == 200

    mapped = client.get("/api/simulation/map")
    assert mapped.status_code == 200
    assert mapped.json()["min_lng"] < mapped.json()["max_lng"]
    assert mapped.json()["min_lat"] < mapped.json()["max_lat"]

    seeded = client.post(
        "/api/simulation/seed",
        json={
            "seed": 42,
            "merchant_count": 6,
            "rider_count": 5,
            "order_count": 0,
            "clear_existing": True,
        },
    )
    assert seeded.status_code == 200
    body = seeded.json()
    assert body["seed"] == 42
    assert body["cleared"] is True
    assert len(body["merchants"]) == 6
    assert len(body["riders"]) == 5
    assert body["merchants"][0]["name"] == "华强北美食城"

    first = client.post(
        "/api/simulation/orders/generate",
        json={"seed": 42, "count": 5, "clear_orders": True},
    )
    second = client.post(
        "/api/simulation/orders/generate",
        json={"seed": 42, "count": 5, "clear_orders": True},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["created"] == 5
    assert [_order_fingerprint(o) for o in first.json()["orders"]] == [
        _order_fingerprint(o) for o in second.json()["orders"]
    ]

    status = client.get("/api/simulation/status")
    assert status.status_code == 200
    assert status.json()["seed"] == 42
    assert status.json()["order_count"] == 5

    merchant_id = body["merchants"][0]["id"]
    rider_id = body["riders"][0]["id"]
    placed = client.post(
        "/api/simulation/place",
        json={
            "merchants": [{"id": merchant_id, "lng": 114.0700, "lat": 22.5350}],
            "riders": [{"id": rider_id, "lng": 114.0800, "lat": 22.5400, "status": "idle"}],
        },
    )
    assert placed.status_code == 200
    assert placed.json()["merchants"][0]["lng"] == 114.0700
    assert placed.json()["riders"][0]["lat"] == 22.5400

    orders = client.get("/api/orders")
    assert orders.status_code == 200
    assert len(orders.json()) == 5


def test_simulation_api_validation() -> None:
    client = _client()
    client.post("/api/simulation/seed", json={"seed": 1, "clear_existing": True})

    empty_place = client.post("/api/simulation/place", json={})
    assert empty_place.status_code == 400

    missing_merchant = client.post(
        "/api/simulation/orders/generate",
        json={"seed": 1, "count": 1, "merchant_ids": [99999]},
    )
    assert missing_merchant.status_code == 400
    assert "商家不存在" in missing_merchant.json()["detail"]
