"""订单服务：CRUD + 接单流转（不含遗传算法）。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.enums import OrderStatus
from app.models.order import Order
from app.schemas.order import OrderCreate, OrderUpdate
from app.services.order_mapper import OrderMapper


class DuplicateOrderNoError(ValueError):
    """订单号已存在。"""


class OrderService:
    def __init__(self, session: Session) -> None:
        self._session = session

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

    def accept_order(self, order_id: int, prep_minutes: int) -> Order | None:
        """商家接单：待接单 → 待派单，并记下出餐预估。"""
        order = self.get_order(order_id)
        if order is None:
            return None
        if order.status != OrderStatus.PENDING_ACCEPT:
            raise ValueError("只有待接单可以接单")
        order.status = OrderStatus.PENDING_DISPATCH
        order.estimated_prep_minutes = prep_minutes
        self._session.commit()
        return self.get_order(order_id)

    def _next_order_no(self) -> str:
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        # 短号便于大屏展示；冲突时由 IntegrityError 回退重试由调用方处理
        count = self._session.scalar(select(Order.id).order_by(Order.id.desc()).limit(1))
        suffix = (count or 1000) + 1
        return f"{stamp}-{suffix}"

    @staticmethod
    def to_read(order: Order):
        return OrderMapper.to_read(order)
