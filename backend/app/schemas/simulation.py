"""仿真 API Schema。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import RiderStatus
from app.schemas.merchant import MerchantRead
from app.schemas.order import OrderRead
from app.schemas.rider import RiderRead


class GeoFrameRead(BaseModel):
    """仿真地理包围盒（GCJ-02 经纬度）。"""

    min_lng: float
    max_lng: float
    min_lat: float
    max_lat: float


class SimulationStatusRead(BaseModel):
    seed: Optional[int] = None
    map: GeoFrameRead
    merchant_count: int
    rider_count: int
    order_count: int
    pending_accept: int
    pending_dispatch: int
    delivering: int


class SeedScenarioRequest(BaseModel):
    seed: int = Field(default=42, description="可复现随机种子")
    merchant_count: int = Field(default=6, ge=1, le=32)
    rider_count: int = Field(default=5, ge=1, le=64)
    order_count: int = Field(default=0, ge=0, le=200)
    clear_existing: bool = Field(
        default=True,
        description="是否清空已有商家/骑手/订单后再写入",
    )
    use_catalog_anchors: bool = Field(
        default=True,
        description="优先使用江湾区目录锚点；超出部分再随机落点",
    )


class SeedScenarioResponse(BaseModel):
    seed: int
    cleared: bool
    merchants: list[MerchantRead]
    riders: list[RiderRead]
    orders: list[OrderRead]
    status: SimulationStatusRead


class GenerateOrdersRequest(BaseModel):
    seed: int = Field(default=42, description="可复现随机种子")
    count: int = Field(default=8, ge=0, le=200)
    merchant_ids: Optional[list[int]] = Field(
        default=None,
        description="限定商家；缺省用库中全部商家",
    )
    clear_orders: bool = Field(
        default=False,
        description="生成前是否清空已有订单",
    )


class GenerateOrdersResponse(BaseModel):
    seed: int
    created: int
    orders: list[OrderRead]
    status: SimulationStatusRead


class PlaceMerchantSpec(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    address: Optional[str] = None
    lng: Optional[float] = None
    lat: Optional[float] = None


class PlaceRiderSpec(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    status: Optional[RiderStatus] = None
    lng: Optional[float] = None
    lat: Optional[float] = None


class PlaceEntitiesRequest(BaseModel):
    seed: Optional[int] = Field(
        default=None,
        description="缺省坐标时用 seed 在网格内随机落点",
    )
    merchants: Optional[list[PlaceMerchantSpec]] = None
    riders: Optional[list[PlaceRiderSpec]] = None
    replace: bool = Field(
        default=False,
        description="为 True 时先清空对应实体再写入（清商家会清空订单）",
    )


class PlaceEntitiesResponse(BaseModel):
    merchants: list[MerchantRead]
    riders: list[RiderRead]
    status: SimulationStatusRead
