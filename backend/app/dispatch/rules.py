"""Rule-based fallback planner with at least three decision branches."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.geo import DistanceProvider, HaversineDistanceProvider
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider, RouteStop


class RulesPlanner(DispatchPlanner):
    """Rules mode (≥3 branches), evaluated in order per pending order:

    1. **urgent** — due soon → nearest rider (timeout-first)
    2. **batch_merchant** — prefer a rider already serving the same merchant
    3. **load_balance** — least in-hand load, then nearest pickup
    """

    def __init__(
        self,
        *,
        urgent_within_minutes: int = 20,
        distance: DistanceProvider | None = None,
    ) -> None:
        self._urgent_within_minutes = urgent_within_minutes
        self._distance_provider = distance or HaversineDistanceProvider()

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "rules",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        del mode, merchants
        if not orders or not riders:
            return []

        clock = self._ensure_utc(now or datetime.now(timezone.utc))
        urgent_cutoff = clock + timedelta(minutes=self._urgent_within_minutes)
        far_future = datetime.max.replace(tzinfo=timezone.utc)
        ranked = sorted(
            orders,
            key=lambda o: (
                o.due_at is None,
                self._ensure_utc(o.due_at) if o.due_at is not None else far_future,
                o.id,
            ),
        )
        loads = {rider.id: int(rider.active_load) for rider in riders}
        merchant_affinity: dict[int, set[int]] = {
            rider.id: set(rider.serving_merchant_ids) for rider in riders
        }
        seq_by_rider: dict[int, int] = {rider.id: 0 for rider in riders}
        assignments: list[Assignment] = []

        for order in ranked:
            rider, branch, reason = self._choose(
                order,
                list(riders),
                loads,
                merchant_affinity,
                urgent_cutoff,
            )
            if rider is None:
                continue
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
                    rider_id=rider.id,
                    sequence=seq_by_rider[rider.id],
                    route_stops=stops,
                    reason=reason,
                    branch=branch,
                )
            )
            seq_by_rider[rider.id] += 1
            loads[rider.id] = loads.get(rider.id, 0) + 1
            if order.merchant_id is not None:
                merchant_affinity[rider.id].add(order.merchant_id)
        return assignments

    def _choose(
        self,
        order: PlanOrder,
        riders: list[PlanRider],
        loads: dict[int, int],
        merchant_affinity: dict[int, set[int]],
        urgent_cutoff: datetime,
    ) -> tuple[PlanRider | None, str, str]:
        if not riders:
            return None, "", ""

        # Branch 1: urgent / near-timeout → nearest rider.
        if self._is_urgent(order, urgent_cutoff):
            pick = min(
                riders,
                key=lambda r: (self._distance(r, order), r.id),
            )
            return pick, "urgent", "临近超时：派给距取餐点最近的骑手"

        # Branch 2: same-merchant batching within this plan + prior affinity.
        if order.merchant_id is not None:
            batch = [
                r
                for r in riders
                if order.merchant_id in merchant_affinity.get(r.id, set())
            ]
            if batch:
                pick = min(
                    batch,
                    key=lambda r: (loads[r.id], self._distance(r, order), r.id),
                )
                return pick, "batch_merchant", "同店拼单：派给已服务该商家的骑手"

        # Branch 3: load balance then proximity.
        pick = min(
            riders,
            key=lambda r: (loads[r.id], self._distance(r, order), r.id),
        )
        peers = [r for r in riders if loads[r.id] == loads[pick.id]]
        reason = (
            "负载均衡：在手单相同，离取餐点更近"
            if len(peers) > 1
            else "负载均衡：在手单更少"
        )
        return pick, "load_balance", reason

    def _distance(self, rider: PlanRider, order: PlanOrder) -> float:
        return self._distance_provider.distance_m(rider.position, order.pickup)

    @classmethod
    def _is_urgent(cls, order: PlanOrder, urgent_cutoff: datetime) -> bool:
        due = order.due_at
        if due is None:
            return False
        return cls._ensure_utc(due) <= urgent_cutoff

    @staticmethod
    def _ensure_utc(value: datetime) -> datetime:
        """Treat naive timestamps as UTC so SQLite/Postgres mixes sort safely."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
