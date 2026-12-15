"""领域枚举（订单 / 骑手状态）。"""

from __future__ import annotations

import enum


class OrderStatus(str, enum.Enum):
    """订单生命周期（骨架；与界面规范对齐的最小集合）。"""

    PENDING_ACCEPT = "pending_accept"  # 待接单（商家）
    PENDING_DISPATCH = "pending_dispatch"  # 待派单
    DELIVERING = "delivering"  # 配送中
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class RiderStatus(str, enum.Enum):
    IDLE = "idle"
    DELIVERING = "delivering"
    OFFLINE = "offline"
