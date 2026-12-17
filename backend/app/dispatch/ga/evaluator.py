"""染色体适应度：超时单数 × 大权重 + 总配送时长（PDPTW 仿真）。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from app.dispatch.ga.chromosome import Chromosome, build_stop_sequence, orders_for_rider
from app.dispatch.ga.config import GeneticConfig
from app.dispatch.types import (
    Assignment,
    PlanOrder,
    PlanRider,
    RouteStop,
)


def _as_utc(value: datetime | None, fallback: datetime) -> datetime:
    if value is None:
        return fallback
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class FitnessBreakdown:
    overtime_count: int
    total_delivery_minutes: float
    load_penalty: float
    score: float


@dataclass
class EvaluatedPlan:
    fitness: FitnessBreakdown
    assignments: list[Assignment]


class RouteEvaluator:
    """把染色体解码为各骑手路径并计算多目标标量。"""

    def __init__(self, config: GeneticConfig) -> None:
        self._config = config

    def evaluate(
        self,
        chromosome: Chromosome,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        *,
        now: datetime,
    ) -> EvaluatedPlan:
        if len(orders) != len(chromosome.assignment):
            raise ValueError("chromosome size must match orders")
        if not riders:
            empty = FitnessBreakdown(0, 0.0, 0.0, 0.0)
            return EvaluatedPlan(fitness=empty, assignments=[])

        assignments: list[Assignment] = []
        overtime = 0
        total_minutes = 0.0
        load_penalty = 0.0

        for rider_idx, rider in enumerate(riders):
            order_indices = orders_for_rider(chromosome, rider_idx)
            if not order_indices:
                continue
            load_penalty += (
                float(rider.active_load + len(order_indices))
                * self._config.load_penalty_per_order
            )
            rider_result = self._simulate_rider(
                rider=rider,
                order_indices=order_indices,
                orders=orders,
                now=now,
            )
            overtime += rider_result.fitness.overtime_count
            total_minutes += rider_result.fitness.total_delivery_minutes
            assignments.extend(rider_result.assignments)

        score = (
            overtime * self._config.overtime_weight
            + total_minutes
            + load_penalty
        )
        fitness = FitnessBreakdown(
            overtime_count=overtime,
            total_delivery_minutes=total_minutes,
            load_penalty=load_penalty,
            score=score,
        )
        assignments.sort(key=lambda item: (item.rider_id, item.sequence, item.order_id))
        return EvaluatedPlan(fitness=fitness, assignments=assignments)

    def _simulate_rider(
        self,
        *,
        rider: PlanRider,
        order_indices: Sequence[int],
        orders: Sequence[PlanOrder],
        now: datetime,
    ) -> EvaluatedPlan:
        """近邻改进的取送序列仿真。"""
        stops = self._nearest_neighbor_stops(order_indices, orders, rider.position)
        return self._replay_stops(
            rider=rider,
            stops=stops,
            orders=orders,
            now=now,
        )

    def _nearest_neighbor_stops(
        self,
        order_indices: Sequence[int],
        orders: Sequence[PlanOrder],
        start: tuple[float, float],
    ) -> list[tuple[int, str]]:
        """在 precedence 约束下做贪心近邻：未取不送。"""
        pending_pickups = set(order_indices)
        pending_dropoffs: set[int] = set()
        done: set[int] = set()
        sequence: list[tuple[int, str]] = []
        x, y = start

        while pending_pickups or pending_dropoffs:
            candidates: list[tuple[float, int, str]] = []
            for idx in pending_pickups:
                px, py = orders[idx].pickup
                candidates.append((math.hypot(x - px, y - py), idx, "pickup"))
            for idx in pending_dropoffs:
                dx, dy = orders[idx].dropoff
                candidates.append((math.hypot(x - dx, y - dy), idx, "dropoff"))
            if not candidates:
                # 理论上不应发生；回退到严格 P-D 对
                return build_stop_sequence(order_indices)
            candidates.sort()
            _, order_idx, kind = candidates[0]
            sequence.append((order_idx, kind))
            if kind == "pickup":
                px, py = orders[order_idx].pickup
                x, y = px, py
                pending_pickups.remove(order_idx)
                pending_dropoffs.add(order_idx)
            else:
                dx, dy = orders[order_idx].dropoff
                x, y = dx, dy
                pending_dropoffs.remove(order_idx)
                done.add(order_idx)
        return sequence

    def _replay_stops(
        self,
        *,
        rider: PlanRider,
        stops: Sequence[tuple[int, str]],
        orders: Sequence[PlanOrder],
        now: datetime,
    ) -> EvaluatedPlan:
        speed = self._config.speed_units_per_minute
        t = _as_utc(now, now)
        x, y = rider.position
        overtime = 0
        # 该骑手完成最后一单相对 now 的分钟数，作为「配送时长」贡献
        finish = t
        per_order_eta: dict[int, datetime] = {}
        per_order_late: dict[int, bool] = {}
        per_order_stops: dict[int, list[RouteStop]] = {}
        for order_idx, _ in stops:
            per_order_stops.setdefault(order_idx, [])

        for order_idx, kind in stops:
            order = orders[order_idx]
            target = order.pickup if kind == "pickup" else order.dropoff
            dist = math.hypot(x - target[0], y - target[1])
            travel_min = dist / speed
            t = t + timedelta(minutes=travel_min)
            if kind == "pickup":
                ready = _as_utc(order.ready_at, t)
                if t < ready:
                    t = ready
                t = t + timedelta(minutes=self._config.pickup_service_minutes)
            else:
                t = t + timedelta(minutes=self._config.dropoff_service_minutes)
                due = order.due_at
                late = False
                if due is not None:
                    due_utc = _as_utc(due, t)
                    late = t > due_utc
                    if late:
                        overtime += 1
                per_order_eta[order_idx] = t
                per_order_late[order_idx] = late
            stop = RouteStop(
                order_id=order.id,
                kind="pickup" if kind == "pickup" else "dropoff",
                x=float(target[0]),
                y=float(target[1]),
                eta=t,
                late=per_order_late.get(order_idx, False) if kind == "dropoff" else False,
            )
            per_order_stops[order_idx].append(stop)
            x, y = target
            finish = t

        total_minutes = max(0.0, (finish - _as_utc(now, now)).total_seconds() / 60.0)
        # sequence：按首次出现在路径中的顺序
        first_seen: list[int] = []
        for order_idx, _ in stops:
            if order_idx not in first_seen:
                first_seen.append(order_idx)

        assignments = [
            Assignment(
                order_id=orders[order_idx].id,
                rider_id=rider.id,
                sequence=seq,
                route_stops=tuple(per_order_stops.get(order_idx, [])),
                delivery_eta=per_order_eta.get(order_idx),
                overdue=per_order_late.get(order_idx, False),
            )
            for seq, order_idx in enumerate(first_seen)
        ]
        fitness = FitnessBreakdown(
            overtime_count=overtime,
            total_delivery_minutes=total_minutes,
            load_penalty=0.0,
            score=0.0,
        )
        return EvaluatedPlan(fitness=fitness, assignments=assignments)
