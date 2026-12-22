"""领域枚举（订单 / 骑手状态）。"""

from __future__ import annotations

import enum


class OrderStatus(str, enum.Enum):
    """订单生命周期（对齐美团式细分：接单 → 派单 → 取餐 → 配送 → 送达）。"""

    PENDING_ACCEPT = "pending_accept"  # 待接单（商家）
    PENDING_DISPATCH = "pending_dispatch"  # 待派单
    DELIVERING = "delivering"  # 取餐中（骑手已接单，前往门店）
    PICKED_UP = "picked_up"  # 配送中（骑手已取餐，送往顾客）
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class RiderStatus(str, enum.Enum):
    IDLE = "idle"
    DELIVERING = "delivering"
    OFFLINE = "offline"
