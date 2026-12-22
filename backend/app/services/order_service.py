"""订单服务：生命周期、待派池、执行跟踪；接单可触发重规划。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import AppSettings, get_settings
from app.models.enums import OrderStatus, RiderStatus
from app.models.order import Order
from app.models.rider import Rider
from app.schemas.order import OrderCreate, OrderUpdate
from app.services.dispatch_service import DispatchResult, DispatchService
from app.services.order_mapper import OrderMapper


class DuplicateOrderNoError(ValueError):
    """订单号已存在。"""


class OrderService:
    def __init__(
        self,
        session: Session,
        settings: AppSettings | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()

    def list_orders(
        self,
        status: OrderStatus | None = None,
        merchant_id: int | None = None,
    ) -> list[Order]:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .order_by(Order.id.desc())
        )
        if status is not None:
            stmt = stmt.where(Order.status == status)
        if merchant_id is not None:
            stmt = stmt.where(Order.merchant_id == merchant_id)
        return list(self._session.scalars(stmt).unique().all())

    def pending_pool(self) -> list[Order]:
        """待派订单池（感知输入）。"""
        return self.list_orders(status=OrderStatus.PENDING_DISPATCH)

    def get_order(self, order_id: int) -> Order | None:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .where(Order.id == order_id)
        )
        return self._session.scalars(stmt).unique().first()

    def create_order(self, payload: OrderCreate) -> Order:
        order_no = payload.order_no or self._next_order_no()
        pickup = payload.pickup_address
        pickup_x = payload.pickup_x
        pickup_y = payload.pickup_y
        if payload.merchant_id is not None:
            from app.models.merchant import Merchant

            merchant = self._session.get(Merchant, payload.merchant_id)
            if merchant is not None:
                if not pickup:
                    pickup = merchant.name
                if pickup_x is None:
                    pickup_x = merchant.grid_x
                if pickup_y is None:
                    pickup_y = merchant.grid_y
        route = payload.route_points
        if route is None and (
            pickup_x is not None
            and pickup_y is not None
            and payload.dropoff_x is not None
            and payload.dropoff_y is not None
        ):
            route = [
                [float(pickup_x), float(pickup_y)],
                [float(payload.dropoff_x), float(payload.dropoff_y)],
            ]
        order = Order(
            order_no=order_no,
            merchant_id=payload.merchant_id,
            items_summary=payload.items_summary,
            pickup_address=pickup,
            dropoff_address=payload.dropoff_address,
            required_delivery_at=payload.required_delivery_at,
            pickup_x=pickup_x,
            pickup_y=pickup_y,
            dropoff_x=payload.dropoff_x,
            dropoff_y=payload.dropoff_y,
            route_points=route,
            progress=0.0,
            status=OrderStatus.PENDING_ACCEPT,
        )
        self._session.add(order)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            detail = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
            if "order_no" in detail or "UNIQUE" in detail.upper():
                raise DuplicateOrderNoError(
                    f"订单号已存在: {order_no}"
                ) from exc
            raise
        return self.get_order(order.id) or order

    def update_order(self, order_id: int, payload: OrderUpdate) -> Order | None:
        order = self.get_order(order_id)
        if order is None:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(order, key, value)
        self._session.commit()
        return self.get_order(order_id)

    def accept_order(
        self,
        order_id: int,
        prep_minutes: int | None = None,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        """商家接单：待接单 → 待派单；可选自动派单重规划。"""
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status != OrderStatus.PENDING_ACCEPT:
            raise ValueError("只有待接单可以接单")

        minutes = prep_minutes
        if minutes is None and order.merchant is not None:
            minutes = order.merchant.typical_prep_minutes
        if minutes is None:
            minutes = 15
        order.status = OrderStatus.PENDING_DISPATCH
        order.estimated_prep_minutes = minutes
        self._session.commit()
        refreshed = self.get_order(order_id)

        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        dispatch_result: Optional[DispatchResult] = None
        if should:
            dispatch_result = self._dispatch().replan(
                trigger="new_order",
                mode=self._settings.dispatch_default_mode,
            )
            self._session.expire_all()
            refreshed = self.get_order(order_id)
        return refreshed, dispatch_result

    def mark_picked_up(self, order_id: int) -> Order | None:
        """执行跟踪：配送中订单标记已取餐。"""
        order = self.get_order(order_id)
        if order is None:
            return None
        if order.status != OrderStatus.DELIVERING:
            raise ValueError("只有配送中订单可以标记取餐")
        order.progress = max(float(order.progress or 0.0), 0.45)
        self._session.commit()
        return self.get_order(order_id)

    def complete_order(
        self,
        order_id: int,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        """执行跟踪：送达完成；骑手无在手单时回空闲，并触发重规划。"""
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status != OrderStatus.DELIVERING:
            raise ValueError("只有配送中订单可以完成送达")

        rider_id = order.rider_id
        order.status = OrderStatus.DELIVERED
        order.progress = 1.0
        order.eta_at = datetime.now(timezone.utc)
        self._session.commit()

        if rider_id is not None:
            self._release_rider_if_idle(rider_id)

        dispatch_result: Optional[DispatchResult] = None
        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        if should:
            dispatch_result = self._dispatch().replan(
                trigger="rider_state_change",
                mode=self._settings.dispatch_default_mode,
            )
        return self.get_order(order_id), dispatch_result

    def cancel_order(
        self,
        order_id: int,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}:
            raise ValueError("已完成或已取消的订单不能再取消")

        rider_id = order.rider_id
        was_delivering = order.status == OrderStatus.DELIVERING
        order.status = OrderStatus.CANCELLED
        self._session.commit()

        rider_freed = False
        if was_delivering and rider_id is not None:
            rider_freed = self._release_rider_if_idle(rider_id)

        dispatch_result: Optional[DispatchResult] = None
        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        if should and rider_freed:
            dispatch_result = self._dispatch().replan(
                trigger="rider_state_change",
                mode=self._settings.dispatch_default_mode,
            )
        return self.get_order(order_id), dispatch_result

    def _release_rider_if_idle(self, rider_id: int) -> bool:
        """If the rider has no remaining delivering orders, mark idle. Returns True if freed."""
        remaining = self._session.scalar(
            select(Order.id)
            .where(
                Order.rider_id == rider_id,
                Order.status == OrderStatus.DELIVERING,
            )
            .limit(1)
        )
        if remaining is not None:
            return False
        rider = self._session.get(Rider, rider_id)
        if rider is not None and rider.status == RiderStatus.DELIVERING:
            rider.status = RiderStatus.IDLE
            self._session.commit()
            return True
        return False

    def _dispatch(self) -> DispatchService:
        return DispatchService(
            self._session,
            auto_apply=True,
            urgent_within_minutes=self._settings.dispatch_urgent_within_minutes,
            default_mode=self._settings.dispatch_default_mode,
        )

    def _next_order_no(self) -> str:
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        count = self._session.scalar(select(Order.id).order_by(Order.id.desc()).limit(1))
        suffix = (count or 1000) + 1
        return f"{stamp}-{suffix}"

    @staticmethod
    def to_read(order: Order):
        return OrderMapper.to_read(order)
