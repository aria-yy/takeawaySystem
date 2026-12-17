"""Stream B ownership: PDPTW genetic solver.

Until Stream B lands, ``GeneticPDPTWSolver`` is a stub that returns no
assignments. Stream B should replace this package in place and keep the
``DispatchPlanner.plan`` signature used by ``DispatchService``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider


@dataclass
class GeneticConfig:
    """Placeholder config; Stream B expands fields."""

    population_size: int = 40
    generations: int = 80


class GeneticPDPTWSolver(DispatchPlanner):
    """Stub GA planner — Stream B replaces with the real solver."""

    def __init__(self, config: GeneticConfig | None = None) -> None:
        self.config = config or GeneticConfig()

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "ga",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        del orders, riders, merchants, mode, now
        return []


__all__ = [
    "GeneticConfig",
    "GeneticPDPTWSolver",
]
