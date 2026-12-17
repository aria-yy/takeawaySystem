"""调度器抽象：plan(orders, riders, merchants, mode) -> assignments。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Sequence

from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider


class DispatchPlanner(ABC):
    """决策侧策略接口（handoff：rules | ga | greedy）。"""

    @abstractmethod
    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "ga",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        """产出订单分配（及可选取送顺序）。空输入返回 []。"""
