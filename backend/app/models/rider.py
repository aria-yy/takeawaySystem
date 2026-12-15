"""骑手 ORM 模型。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Enum, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import RiderStatus

if TYPE_CHECKING:
    from app.models.order import Order


class Rider(Base):
    __tablename__ = "riders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[RiderStatus] = mapped_column(
        Enum(
            RiderStatus,
            name="rider_status",
            native_enum=False,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
        default=RiderStatus.IDLE,
    )
    grid_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    grid_y: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    orders: Mapped[list[Order]] = relationship(back_populates="rider")
