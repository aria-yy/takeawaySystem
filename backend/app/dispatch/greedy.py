"""Greedy baseline: each order goes to the nearest rider (ignore load)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.geo import DistanceProvider, HaversineDistanceProvider
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider, RouteStop


class GreedyPlanner(DispatchPlanner):
    """Baseline «抢单/贪心» mode for strategy comparison."""

    def __init__(self, *, distance: DistanceProvider | None = None) -> None:
        self._distance_provider = distance or HaversineDistanceProvider()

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
                    self._distance_provider.distance_m(rider.position, order.pickup),
                    rider.id,
                ),
            )
            stops = (
                RouteStop(
                    order_id=order.id,
                    kind="pickup",
                    lng=order.pickup[0],
                    lat=order.pickup[1],
                ),
                RouteStop(
                    order_id=order.id,
                    kind="dropoff",
                    lng=order.dropoff[0],
                    lat=order.dropoff[1],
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
