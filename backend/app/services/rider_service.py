"""骑手服务：位置/状态、在手订单；状态变化可触发重规划。"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import AppSettings, get_settings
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

    def to_read(self, rider: Rider, active_order_count: int | None = None) -> RiderRead:
        if active_order_count is None:
            counts = self.active_order_counts([rider.id])
            active_order_count = counts.get(rider.id, 0)
        return RiderRead(
            id=rider.id,
            name=rider.name,
            status=rider.status,
            lng=rider.lng,
            lat=rider.lat,
            active_order_count=active_order_count,
        )

    @staticmethod
    def orders_to_read(orders: list[Order]):
        return [OrderMapper.to_read(order) for order in orders]
