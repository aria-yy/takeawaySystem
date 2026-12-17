"""订单 ORM 模型。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.models.base import Base
from app.models.enums import OrderStatus
from app.models.merchant import Merchant
from app.models.rider import Rider


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            name="order_status",
            native_enum=False,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
        default=OrderStatus.PENDING_ACCEPT,
    )
    merchant_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("merchants.id"),
        nullable=True,
    )
    rider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("riders.id"),
        nullable=True,
    )
    items_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pickup_address: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    dropoff_address: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    required_delivery_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    estimated_prep_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pickup_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pickup_y: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dropoff_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dropoff_y: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # 示意路线折线（与前端 SVG 1000×800 坐标系一致）；缺省时由取送点直线补齐。
    route_points: Mapped[Optional[list[Any]]] = mapped_column(JSON, nullable=True)
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    eta_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )

    merchant: Mapped[Optional[Merchant]] = relationship(back_populates="orders")
    rider: Mapped[Optional[Rider]] = relationship(back_populates="orders")
