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
        merchant=SimpleNamespace(name="岗厦·潮汕砂锅粥"),
        rider=None,
        items_summary="鱼香肉丝",
        pickup_address="岗厦·潮汕砂锅粥",
        dropoff_address="大百汇大厦",
        required_delivery_at=None,
        estimated_prep_minutes=None,
        pickup_lng=114.0700,
        pickup_lat=22.5350,
        dropoff_lng=114.0710,
        dropoff_lat=22.5350,
        route_points=None,
        progress=0.0,
        eta_at=None,
        pickup_eta_at=None,
        real_distance_km=None,
        real_duration_minutes=None,
        created_at=datetime.now(timezone.utc),
    )
    read = OrderMapper.to_read(order)  # type: ignore[arg-type]
    assert read.merchant_name == "岗厦·潮汕砂锅粥"
    assert read.route_points == [[114.0700, 22.5350], [114.0710, 22.5350]]
    # 0.001° lng ≈ 103 m × 1.35 道路系数 ≈ 139 m → 0.1 km
    assert read.distance_km == 0.1
    assert read.is_overdue is False
