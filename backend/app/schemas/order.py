"""订单 Schema。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import OrderStatus
from app.schemas.common import ORMModel


class OrderCreate(BaseModel):
    order_no: str = Field(min_length=1, max_length=32)
    merchant_id: Optional[int] = None
    items_summary: str = ""
    pickup_address: str = ""
    dropoff_address: str = ""
    required_delivery_at: Optional[datetime] = None
    pickup_x: Optional[float] = None
    pickup_y: Optional[float] = None
    dropoff_x: Optional[float] = None
    dropoff_y: Optional[float] = None


class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    rider_id: Optional[int] = None
    estimated_prep_minutes: Optional[int] = Field(default=None, ge=1, le=60)


class OrderRead(ORMModel):
    id: int
    order_no: str
    status: OrderStatus
    merchant_id: Optional[int] = None
    rider_id: Optional[int] = None
    items_summary: str
    pickup_address: str
    dropoff_address: str
    required_delivery_at: Optional[datetime] = None
    estimated_prep_minutes: Optional[int] = None
    pickup_x: Optional[float] = None
    pickup_y: Optional[float] = None
    dropoff_x: Optional[float] = None
    dropoff_y: Optional[float] = None
    created_at: datetime
