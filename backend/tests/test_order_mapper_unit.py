"""OrderMapper 纯函数冒烟（不依赖数据库）。"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from app.models.enums import OrderStatus
from app.services.order_mapper import OrderMapper


def test_order_mapper_straight_route_and_distance() -> None:
    order = SimpleNamespace(
        id=1,
        order_no="1001",
        status=OrderStatus.PENDING_ACCEPT,
        merchant_id=1,
        rider_id=None,
        merchant=SimpleNamespace(name="南巷小厨"),
        rider=None,
        items_summary="鱼香肉丝",
        pickup_address="南巷小厨",
        dropoff_address="星河大厦 B 座",
        required_delivery_at=None,
        estimated_prep_minutes=None,
        pickup_x=0.0,
        pickup_y=0.0,
        dropoff_x=90.0,
        dropoff_y=0.0,
        route_points=None,
        progress=0.0,
        eta_at=None,
        created_at=datetime.now(timezone.utc),
    )
    read = OrderMapper.to_read(order)  # type: ignore[arg-type]
    assert read.merchant_name == "南巷小厨"
    assert read.route_points == [[0.0, 0.0], [90.0, 0.0]]
    assert read.distance_km == 0.1
    assert read.is_overdue is False
