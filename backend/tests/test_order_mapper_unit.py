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
        dropoff_x=260.0,
        dropoff_y=0.0,
        route_points=None,
        progress=0.0,
        eta_at=None,
        created_at=datetime.now(timezone.utc),
    )
    read = OrderMapper.to_read(order)  # type: ignore[arg-type]
    assert read.merchant_name == "南巷小厨"
    assert read.route_points == [[0.0, 0.0], [260.0, 0.0]]
    assert read.distance_km == 1.0
    assert read.is_overdue is False


def test_order_mapper_seed_1033_polyline_matches_sample_km() -> None:
    """种子 #1033 五点路线应按示意图比例显示约 2.3 km，而不是 0.7 km。"""
    route = [[793, 511], [775, 598], [630, 600], [570, 500], [326, 536]]
    order = SimpleNamespace(
        id=1033,
        order_no="1033",
        status=OrderStatus.DELIVERING,
        merchant_id=6,
        rider_id=5,
        merchant=SimpleNamespace(name="阿福生煎"),
        rider=SimpleNamespace(name="李航"),
        items_summary="鲜肉生煎",
        pickup_address="阿福生煎",
        dropoff_address="滨江公寓 2 栋",
        required_delivery_at=None,
        estimated_prep_minutes=10,
        pickup_x=793.0,
        pickup_y=511.0,
        dropoff_x=326.0,
        dropoff_y=536.0,
        route_points=route,
        progress=0.31,
        eta_at=None,
        created_at=datetime.now(timezone.utc),
    )
    read = OrderMapper.to_read(order)  # type: ignore[arg-type]
    assert read.route_points == [[float(x), float(y)] for x, y in route]
    assert read.distance_km == 2.3
