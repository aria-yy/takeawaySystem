"""骑手服务：位置/状态、在手订单；状态变化可触发重规划。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import AppSettings, get_settings
from app.dispatch.geo import HaversineDistanceProvider


def clamp01(value: float) -> float:
    """钳制到 [0, 1]。"""
    return min(1.0, max(0.0, value))
from app.models.enums import OrderStatus, RiderStatus
from app.models.order import Order
from app.models.rider import Rider
from app.schemas.rider import RiderCreate, RiderRead, RiderUpdate
from app.services.dispatch_service import DispatchResult, DispatchService
from app.services.order_mapper import OrderMapper


class RiderService:
    def __init__(
        self,
        session: Session,
        settings: AppSettings | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()

    def list_riders(self) -> list[Rider]:
        return list(self._session.scalars(select(Rider).order_by(Rider.id)).all())

    def get_rider(self, rider_id: int) -> Rider | None:
        return self._session.get(Rider, rider_id)

    def create_rider(self, payload: RiderCreate) -> Rider:
        rider = Rider(
            name=payload.name,
            status=payload.status,
            lng=payload.lng,
            lat=payload.lat,
        )
        self._session.add(rider)
        self._session.commit()
        self._session.refresh(rider)
        return rider

    def update_rider(
        self,
        rider_id: int,
        payload: RiderUpdate,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Rider | None, Optional[DispatchResult]]:
        rider = self.get_rider(rider_id)
        if rider is None:
            return None, None

        before_status = rider.status
        before_pos = (rider.lng, rider.lat)
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(rider, key, value)
        self._session.commit()
        self._session.refresh(rider)

        status_changed = "status" in data and rider.status != before_status
        position_changed = (
            ("lng" in data or "lat" in data)
            and (rider.lng, rider.lat) != before_pos
        )
        # Offline → online or idle again should replan; position drift alone also can.
        should_replan = status_changed or (
            position_changed and rider.status != RiderStatus.OFFLINE
        )
        dispatch_result: Optional[DispatchResult] = None
        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        if should and should_replan:
            trigger = "rider_state_change" if status_changed else "rider_position_change"
            dispatch_result = DispatchService(
                self._session,
                auto_apply=True,
                urgent_within_minutes=self._settings.dispatch_urgent_within_minutes,
                default_mode=self._settings.dispatch_default_mode,
            ).replan(trigger=trigger, mode=self._settings.dispatch_default_mode)
            rider = self.get_rider(rider_id)
        return rider, dispatch_result

    def active_orders(self, rider_id: int) -> list[Order]:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .where(
                Order.rider_id == rider_id,
                Order.status.in_([OrderStatus.DELIVERING, OrderStatus.PICKED_UP]),
            )
            .order_by(Order.id.asc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def active_order_counts(self, rider_ids: list[int] | None = None) -> dict[int, int]:
        stmt = (
            select(Order.rider_id, func.count())
            .where(
                Order.status.in_([OrderStatus.DELIVERING, OrderStatus.PICKED_UP]),
                Order.rider_id.is_not(None),
            )
            .group_by(Order.rider_id)
        )
        if rider_ids is not None:
            stmt = stmt.where(Order.rider_id.in_(rider_ids))
        rows = self._session.execute(stmt).all()
        return {int(rider_id): int(count) for rider_id, count in rows if rider_id}

    def live_positions(
        self, riders: list[Rider], now: datetime | None = None
    ) -> dict[int, tuple[float, float]]:
        """计算骑手的实时位置（GCJ-02）。

        骑手沿其活跃订单的真实路线随时间移动：
        - 取餐中（delivering）：骑手起点 → 门店 段，按 created→pickup_eta 时间比插值
        - 已取餐（picked_up）：门店 → 顾客 段，按 取餐→ETA 时间比插值
        路线顶点中距 pickup 最近者视为门店。无活跃订单的骑手不返回（保持锚点）。
        """
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        rider_ids = [rider.id for rider in riders]
        if not rider_ids:
            return {}
        active = list(
            self._session.scalars(
                select(Order).where(
                    Order.rider_id.in_(rider_ids),
                    Order.status.in_([OrderStatus.DELIVERING, OrderStatus.PICKED_UP]),
                )
            ).all()
        )
        provider = HaversineDistanceProvider()

        def point_at_fraction(
            route: list[list[float]], frac: float
        ) -> tuple[float, float] | None:
            target = frac * sum(
                provider.distance_m(
                    (route[i - 1][0], route[i - 1][1]), (route[i][0], route[i][1])
                )
                for i in range(1, len(route))
            )
            walked = 0.0
            for i in range(1, len(route)):
                seg = provider.distance_m(
                    (route[i - 1][0], route[i - 1][1]), (route[i][0], route[i][1])
                )
                if walked + seg >= target and seg > 0:
                    t = (target - walked) / seg
                    return (
                        route[i - 1][0] + (route[i][0] - route[i - 1][0]) * t,
                        route[i - 1][1] + (route[i][1] - route[i - 1][1]) * t,
                    )
                walked += seg
            return (route[-1][0], route[-1][1])

        result: dict[int, tuple[float, float]] = {}
        for rider in riders:
            mine = [
                o
                for o in active
                if o.rider_id == rider.id and o.route_points and len(o.route_points) >= 2
            ]
            if not mine:
                continue
            order = min(
                mine,
                key=lambda o: o.required_delivery_at
                or datetime.max.replace(tzinfo=timezone.utc),
            )
            route = order.route_points
            total = sum(
                provider.distance_m(
                    (route[i - 1][0], route[i - 1][1]), (route[i][0], route[i][1])
                )
                for i in range(1, len(route))
            )
            if total <= 0:
                continue
            pickup = (
                float(order.pickup_lng) if order.pickup_lng is not None else route[0][0],
                float(order.pickup_lat) if order.pickup_lat is not None else route[0][1],
            )
            merchant_idx = min(
                range(len(route)),
                key=lambda i: provider.distance_m(
                    (route[i][0], route[i][1]), pickup
                ),
            )
            leg1 = sum(
                provider.distance_m(
                    (route[i - 1][0], route[i - 1][1]), (route[i][0], route[i][1])
                )
                for i in range(1, merchant_idx + 1)
            )
            frac_merchant = min(0.95, leg1 / total)
            created = order.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)

            frac: float | None = None
            if order.status == OrderStatus.DELIVERING and order.pickup_eta_at is not None:
                pickup_eta = order.pickup_eta_at
                if pickup_eta.tzinfo is None:
                    pickup_eta = pickup_eta.replace(tzinfo=timezone.utc)
                span = (pickup_eta - created).total_seconds()
                if span > 0:
                    frac = clamp01((now - created).total_seconds() / span) * frac_merchant
            elif order.status == OrderStatus.PICKED_UP and order.eta_at is not None:
                eta = order.eta_at
                if eta.tzinfo is None:
                    eta = eta.replace(tzinfo=timezone.utc)
                duration = order.real_duration_minutes or 0.0
                picked_at = eta - timedelta(minutes=duration)
                span = (eta - picked_at).total_seconds()
                if span > 0:
                    q = clamp01((now - picked_at).total_seconds() / span)
                    frac = frac_merchant + q * (1 - frac_merchant)
            if frac is None:
                continue
            pos = point_at_fraction(route, min(1.0, max(0.0, frac)))
            if pos is not None:
                result[rider.id] = pos
        return result

    def reconcile_statuses(self) -> int:
        """骑手状态对账：无任何在手单却仍标为配送中的骑手回置为空闲。

        场景：仿真 clear_orders 清单、订单取消等操作后，骑手状态没有
        跟着回收（0 单在手却显示"配送中"）。返回修正的骑手数。
        """
        riders = list(self._session.scalars(select(Rider)).all())
        if not riders:
            return 0
        counts = self.active_order_counts([rider.id for rider in riders])
        changed = 0
        for rider in riders:
            if rider.status == RiderStatus.DELIVERING and counts.get(rider.id, 0) == 0:
                rider.status = RiderStatus.IDLE
                changed += 1
        if changed:
            self._session.commit()
        return changed

    def to_read(
        self,
        rider: Rider,
        active_order_count: int | None = None,
        live_position: tuple[float, float] | None = None,
    ) -> RiderRead:
        if active_order_count is None:
            counts = self.active_order_counts([rider.id])
            active_order_count = counts.get(rider.id, 0)
        lng, lat = rider.lng, rider.lat
        if live_position is not None:
            lng, lat = live_position
        return RiderRead(
            id=rider.id,
            name=rider.name,
            status=rider.status,
            lng=lng,
            lat=lat,
            active_order_count=active_order_count,
        )

    @staticmethod
    def orders_to_read(orders: list[Order]):
        return [OrderMapper.to_read(order) for order in orders]
