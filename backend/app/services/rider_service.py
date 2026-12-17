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
            grid_x=payload.grid_x,
            grid_y=payload.grid_y,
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
        before_pos = (rider.grid_x, rider.grid_y)
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(rider, key, value)
        self._session.commit()
        self._session.refresh(rider)

        status_changed = "status" in data and rider.status != before_status
        position_changed = (
            ("grid_x" in data or "grid_y" in data)
            and (rider.grid_x, rider.grid_y) != before_pos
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
                Order.status == OrderStatus.DELIVERING,
            )
            .order_by(Order.id.asc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def active_order_counts(self, rider_ids: list[int] | None = None) -> dict[int, int]:
        stmt = (
            select(Order.rider_id, func.count())
            .where(
                Order.status == OrderStatus.DELIVERING,
                Order.rider_id.is_not(None),
            )
            .group_by(Order.rider_id)
        )
        if rider_ids is not None:
            stmt = stmt.where(Order.rider_id.in_(rider_ids))
        rows = self._session.execute(stmt).all()
        return {int(rider_id): int(count) for rider_id, count in rows if rider_id}

    def to_read(self, rider: Rider, active_order_count: int | None = None) -> RiderRead:
        if active_order_count is None:
            counts = self.active_order_counts([rider.id])
            active_order_count = counts.get(rider.id, 0)
        return RiderRead(
            id=rider.id,
            name=rider.name,
            status=rider.status,
            grid_x=rider.grid_x,
            grid_y=rider.grid_y,
            active_order_count=active_order_count,
        )

    @staticmethod
    def orders_to_read(orders: list[Order]):
        return [OrderMapper.to_read(order) for order in orders]
