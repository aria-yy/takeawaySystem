"""订单 Schema。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import OrderStatus
from app.schemas.common import ORMModel


class OrderCreate(BaseModel):
    """创建订单。order_no 可省略，由服务端生成。"""

    order_no: Optional[str] = Field(default=None, min_length=1, max_length=32)
    merchant_id: Optional[int] = None
    items_summary: str = ""
    pickup_address: str = ""
    dropoff_address: str = ""
    required_delivery_at: Optional[datetime] = None
    pickup_lng: Optional[float] = None
    pickup_lat: Optional[float] = None
    dropoff_lng: Optional[float] = None
    dropoff_lat: Optional[float] = None
    route_points: Optional[list[list[float]]] = None


class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    rider_id: Optional[int] = None
    estimated_prep_minutes: Optional[int] = Field(default=None, ge=1, le=60)
    progress: Optional[float] = Field(default=None, ge=0, le=1)
    eta_at: Optional[datetime] = None
    route_points: Optional[list[list[float]]] = None


class OrderRead(ORMModel):
    id: int
    order_no: str
    status: OrderStatus
    merchant_id: Optional[int] = None
    rider_id: Optional[int] = None
    merchant_name: Optional[str] = None
    rider_name: Optional[str] = None
    items_summary: str
    pickup_address: str
    dropoff_address: str
    required_delivery_at: Optional[datetime] = None
    estimated_prep_minutes: Optional[int] = None
    pickup_lng: Optional[float] = None
    pickup_lat: Optional[float] = None
    dropoff_lng: Optional[float] = None
    dropoff_lat: Optional[float] = None
    route_points: Optional[list[list[float]]] = None
    progress: float = 0.0
    eta_at: Optional[datetime] = None
    pickup_eta_at: Optional[datetime] = None
    distance_km: float = 0.0
    # 高德真实路网的路程与耗时；直线降级 / 未派单时为空
    real_distance_km: Optional[float] = None
    real_duration_minutes: Optional[float] = None
    is_overdue: bool = False
    created_at: datetime
