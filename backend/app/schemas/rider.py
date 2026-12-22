"""骑手 Schema。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import RiderStatus
from app.schemas.common import ORMModel


class RiderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    status: RiderStatus = RiderStatus.IDLE
    lng: Optional[float] = None
    lat: Optional[float] = None


class RiderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    status: Optional[RiderStatus] = None
    lng: Optional[float] = None
    lat: Optional[float] = None


class RiderRead(ORMModel):
    id: int
    name: str
    status: RiderStatus
    lng: Optional[float] = None
    lat: Optional[float] = None
    active_order_count: int = 0
