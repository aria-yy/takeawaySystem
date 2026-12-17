"""Greedy baseline: each order goes to the nearest rider (ignore load)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider, RouteStop


class GreedyPlanner(DispatchPlanner):
    """Baseline «抢单/贪心» mode for strategy comparison."""

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "greedy",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        del mode, merchants, now
        if not orders or not riders:
            return []

        seq_by_rider: dict[int, int] = {rider.id: 0 for rider in riders}
        assignments: list[Assignment] = []
        for order in orders:
            pick = min(
                riders,
                key=lambda rider: (
                    math.hypot(
                        rider.position[0] - order.pickup[0],
                        rider.position[1] - order.pickup[1],
                    ),
                    rider.id,
                ),
            )
            stops = (
                RouteStop(
                    order_id=order.id,
                    kind="pickup",
                    x=order.pickup[0],
                    y=order.pickup[1],
                ),
                RouteStop(
                    order_id=order.id,
                    kind="dropoff",
                    x=order.dropoff[0],
                    y=order.dropoff[1],
                ),
            )
            assignments.append(
                Assignment(
                    order_id=order.id,
                    rider_id=pick.id,
                    sequence=seq_by_rider[pick.id],
                    route_stops=stops,
                    reason="贪心基线：距取餐点最近",
                    branch="greedy_nearest",
                )
            )
            seq_by_rider[pick.id] += 1
        return assignments
