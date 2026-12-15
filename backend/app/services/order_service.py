"""订单服务：最小 CRUD 骨架（不含调度算法）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.models.order import Order
from app.schemas.order import OrderCreate, OrderUpdate


class DuplicateOrderNoError(ValueError):
    """订单号已存在。"""


class OrderService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_orders(self, status: OrderStatus | None = None) -> list[Order]:
        stmt = select(Order).order_by(Order.id.desc())
        if status is not None:
            stmt = stmt.where(Order.status == status)
        return list(self._session.scalars(stmt).all())

    def get_order(self, order_id: int) -> Order | None:
        return self._session.get(Order, order_id)

    def create_order(self, payload: OrderCreate) -> Order:
        order = Order(
            order_no=payload.order_no,
            merchant_id=payload.merchant_id,
            items_summary=payload.items_summary,
            pickup_address=payload.pickup_address,
            dropoff_address=payload.dropoff_address,
            required_delivery_at=payload.required_delivery_at,
            pickup_x=payload.pickup_x,
            pickup_y=payload.pickup_y,
            dropoff_x=payload.dropoff_x,
            dropoff_y=payload.dropoff_y,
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
                    f"订单号已存在: {payload.order_no}"
                ) from exc
            raise
        self._session.refresh(order)
        return order

    def update_order(self, order_id: int, payload: OrderUpdate) -> Order | None:
        order = self.get_order(order_id)
        if order is None:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(order, key, value)
        self._session.commit()
        self._session.refresh(order)
        return order
