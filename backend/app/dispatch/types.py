"""调度 plan 的纯数据契约（与 ORM 解耦，供规则 / GA / 贪心共用）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Optional


@dataclass(frozen=True)
class PlanOrder:
    """待派（或纳入规划）的订单快照。"""

    id: int
    order_no: str
    pickup: tuple[float, float]
    dropoff: tuple[float, float]
    ready_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    merchant_id: Optional[int] = None


@dataclass(frozen=True)
class PlanRider:
    """可用骑手快照。"""

    id: int
    name: str
    position: tuple[float, float]
    active_load: int = 0
    # Merchants already on this rider's active (delivering) orders — rules batching.
    serving_merchant_ids: frozenset[int] = field(default_factory=frozenset)


@dataclass(frozen=True)
class PlanMerchant:
    """商家位置快照（可选输入；取餐点已在 PlanOrder.pickup）。"""

    id: int
    name: str = ""
    position: tuple[float, float] = (0.0, 0.0)


@dataclass(frozen=True)
class RouteStop:
    """骑手路径上的一个取/送节点（GCJ-02 经纬度）。"""

    order_id: int
    kind: Literal["pickup", "dropoff"]
    lng: float
    lat: float
    eta: Optional[datetime] = None
    late: bool = False


@dataclass(frozen=True)
class Assignment:
    """一条派单结果：订单 → 骑手，附带在该骑手路线中的顺序。"""

    order_id: int
    rider_id: int
    sequence: int
    route_stops: tuple[RouteStop, ...] = field(default_factory=tuple)
    delivery_eta: Optional[datetime] = None
    overdue: bool = False
    # Stream A annotations for explainability; GA may leave defaults.
    reason: str = ""
    branch: str = ""
