"""订单 ORM → 读模型映射（补齐商家/骑手名、真实路程与路线）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from app.dispatch.geo import HaversineDistanceProvider
from app.models.enums import OrderStatus
from app.models.order import Order
from app.schemas.order import OrderRead


class OrderMapper:
    """把持久化订单转成前端可用的 OrderRead。"""

    @classmethod
    @staticmethod
    def _as_utc(value: datetime | None) -> datetime | None:
        """SQLite 读回的 datetime 丢失 tzinfo：库里统一存 UTC 墙钟，
        此处补回 UTC 标记，否则序列化出的 ISO 无偏移、前端按本地时区
        解析 → 显示的时间整体偏移 8 小时。"""
        if value is None or value.tzinfo is not None:
            return value
        return value.replace(tzinfo=timezone.utc)

    @classmethod
    def to_read(cls, order: Order, *, now: datetime | None = None) -> OrderRead:
        route = cls._resolve_route(order)
        return OrderRead(
            id=order.id,
            order_no=order.order_no,
            status=order.status,
            merchant_id=order.merchant_id,
            rider_id=order.rider_id,
            merchant_name=order.merchant.name if order.merchant else None,
            rider_name=order.rider.name if order.rider else None,
            items_summary=order.items_summary,
            pickup_address=order.pickup_address,
            dropoff_address=order.dropoff_address,
            required_delivery_at=cls._as_utc(order.required_delivery_at),
            estimated_prep_minutes=order.estimated_prep_minutes,
            pickup_lng=order.pickup_lng,
            pickup_lat=order.pickup_lat,
            dropoff_lng=order.dropoff_lng,
            dropoff_lat=order.dropoff_lat,
            route_points=route,
            progress=float(order.progress or 0.0),
            eta_at=cls._as_utc(order.eta_at),
            pickup_eta_at=cls._as_utc(order.pickup_eta_at),
            distance_km=cls._distance_km(route),
            real_distance_km=(
                float(order.real_distance_km)
                if order.real_distance_km is not None
                else None
            ),
            real_duration_minutes=(
                float(order.real_duration_minutes)
                if order.real_duration_minutes is not None
                else None
            ),
            is_overdue=cls._is_overdue(order, now),
            created_at=cls._as_utc(order.created_at),
        )

    @staticmethod
    def _is_overdue(order: Order, now: datetime | None) -> bool:
        if order.status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}:
            return False
        due = order.required_delivery_at
        if due is None:
            return False
        clock = now or datetime.now(timezone.utc)
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if clock.tzinfo is None:
            clock = clock.replace(tzinfo=timezone.utc)
        return due < clock

    @staticmethod
    def _resolve_route(order: Order) -> Optional[list[list[float]]]:
        raw: Any = order.route_points
        if isinstance(raw, list) and len(raw) >= 1:
            points: list[list[float]] = []
            for point in raw:
                if (
                    isinstance(point, (list, tuple))
                    and len(point) >= 2
                    and isinstance(point[0], (int, float))
                    and isinstance(point[1], (int, float))
                ):
                    points.append([float(point[0]), float(point[1])])
            if len(points) >= 2:
                return points
        if (
            order.pickup_lng is not None
            and order.pickup_lat is not None
            and order.dropoff_lng is not None
            and order.dropoff_lat is not None
        ):
            return [
                [float(order.pickup_lng), float(order.pickup_lat)],
                [float(order.dropoff_lng), float(order.dropoff_lat)],
            ]
        return None

    @staticmethod
    def _distance_km(route: Optional[list[list[float]]]) -> float:
        if not route or len(route) < 2:
            return 0.0
        provider = HaversineDistanceProvider()
        total_m = 0.0
        for index in range(1, len(route)):
            total_m += provider.distance_m(
                (route[index - 1][0], route[index - 1][1]),
                (route[index][0], route[index][1]),
            )
        return round(total_m / 100) / 10
