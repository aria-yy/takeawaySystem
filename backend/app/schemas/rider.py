"""骑手 Schema。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import RiderStatus
from app.schemas.common import ORMModel


class RiderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    status: RiderStatus = RiderStatus.IDLE
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None


class RiderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    status: Optional[RiderStatus] = None
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None


class RiderRead(ORMModel):
    id: int
    name: str
    status: RiderStatus
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None
    active_order_count: int = 0
