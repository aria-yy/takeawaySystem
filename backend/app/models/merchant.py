"""商家 ORM 模型。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.order import Order


class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    address: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    grid_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    grid_y: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Default prep ETA (minutes) used when sensing / accepting without a one-off override.
    typical_prep_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    orders: Mapped[list[Order]] = relationship(back_populates="merchant")
