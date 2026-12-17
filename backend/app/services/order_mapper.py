"""订单 ORM → 读模型映射（补齐商家/骑手名、示意路程与路线）。"""

from __future__ import annotations

import math
from typing import Any, Optional

from app.models.order import Order
from app.schemas.order import OrderRead


class OrderMapper:
    """把持久化订单转成前端可用的 OrderRead。"""

    @classmethod
    def to_read(cls, order: Order) -> OrderRead:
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
            required_delivery_at=order.required_delivery_at,
            estimated_prep_minutes=order.estimated_prep_minutes,
            pickup_x=order.pickup_x,
            pickup_y=order.pickup_y,
            dropoff_x=order.dropoff_x,
            dropoff_y=order.dropoff_y,
            route_points=route,
            progress=float(order.progress or 0.0),
            eta_at=order.eta_at,
            distance_km=cls._distance_km(route),
            created_at=order.created_at,
        )

    @staticmethod
    def _resolve_route(order: Order) -> Optional[list[list[float]]]:
        raw: Any = order.route_points
        if isinstance(raw, list) and len(raw) >= 2:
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
            order.pickup_x is not None
            and order.pickup_y is not None
            and order.dropoff_x is not None
            and order.dropoff_y is not None
        ):
            return [
                [float(order.pickup_x), float(order.pickup_y)],
                [float(order.dropoff_x), float(order.dropoff_y)],
            ]
        return None

    @staticmethod
    def _distance_km(route: Optional[list[list[float]]]) -> float:
        if not route or len(route) < 2:
            return 0.0
        total_px = 0.0
        for index in range(1, len(route)):
            x0, y0 = route[index - 1]
            x1, y1 = route[index]
            total_px += math.hypot(x1 - x0, y1 - y0)
        # 与前端 scenario.createOrder 一致：约 90 示意像素 ≈ 0.1 km 步进
        return round(total_px / 90) / 10
