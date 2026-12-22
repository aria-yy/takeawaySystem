"""染色体适应度：超时单数 × 大权重 + 总配送时长（PDPTW 仿真）。

距离一律通过 ``DistanceProvider``（默认 Haversine × 道路系数，米），
速度为真实电驴速度（米/分钟），见 ``GeneticConfig.speed_m_per_minute``。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from app.dispatch.ga.chromosome import Chromosome, build_stop_sequence, orders_for_rider
from app.dispatch.ga.config import GeneticConfig
from app.dispatch.geo import DistanceProvider, HaversineDistanceProvider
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


# 与 local_search 共享的停靠序列类型
StopSeq = list[tuple[int, str]]


class RouteEvaluator:
    """把染色体解码为各骑手路径并计算多目标标量。"""

    def __init__(
        self,
        config: GeneticConfig,
        *,
        distance: DistanceProvider | None = None,
    ) -> None:
        self._config = config
        self._distance = distance or HaversineDistanceProvider()

    @property
    def distance_provider(self) -> DistanceProvider:
        return self._distance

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

    def decode_routes(
        self,
        chromosome: Chromosome,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
    ) -> dict[int, StopSeq]:
        """解码：骑手下标 → 停靠序列（供局部搜索精修）。"""
        routes: dict[int, StopSeq] = {}
        for rider_idx, rider in enumerate(riders):
            order_indices = orders_for_rider(chromosome, rider_idx)
            if not order_indices:
                continue
            routes[rider_idx] = self._priority_insertion_stops(
                order_indices, orders, rider.position
            )
        return routes

    def _simulate_rider(
        self,
        *,
        rider: PlanRider,
        order_indices: Sequence[int],
        orders: Sequence[PlanOrder],
        now: datetime,
    ) -> EvaluatedPlan:
        """按染色体 priority 顺序做取送插入解码，再仿真时长/超时。"""
        stops = self._priority_insertion_stops(order_indices, orders, rider.position)
        return self._replay_stops(
            rider=rider,
            stops=stops,
            orders=orders,
            now=now,
        )

    def _priority_insertion_stops(
        self,
        order_indices: Sequence[int],
        orders: Sequence[PlanOrder],
        start: tuple[float, float],
    ) -> StopSeq:
        """
        按 priority 已排好的 order_indices 逐单插入：
        在保持同单 P 先于 D 的前提下，选使路径增量最小的插入位置。
        这样 priority 基因会真实影响适应度（纯近邻会丢掉排列信息）。
        """
        if not order_indices:
            return []
        route: StopSeq = []
        for order_idx in order_indices:
            route = self._best_insert_pd(route, order_idx, orders, start)
        if not route:
            return build_stop_sequence(order_indices)
        return route

    def _best_insert_pd(
        self,
        route: StopSeq,
        order_idx: int,
        orders: Sequence[PlanOrder],
        start: tuple[float, float],
    ) -> StopSeq:
        """把一单的 pickup/dropoff 插入现有路线，枚举合法位置取最短。"""
        n = len(route)
        best: StopSeq | None = None
        best_len: float | None = None
        for pick_pos in range(n + 1):
            for drop_pos in range(pick_pos + 1, n + 2):
                candidate = list(route)
                candidate.insert(pick_pos, (order_idx, "pickup"))
                candidate.insert(drop_pos, (order_idx, "dropoff"))
                length = self._path_length(candidate, orders, start)
                if best_len is None or length < best_len:
                    best_len = length
                    best = candidate
        return best if best is not None else build_stop_sequence([order_idx])

    def _path_length(
        self,
        stops: Sequence[tuple[int, str]],
        orders: Sequence[PlanOrder],
        start: tuple[float, float],
    ) -> float:
        lng, lat = start
        total = 0.0
        for order_idx, kind in stops:
            target = orders[order_idx].pickup if kind == "pickup" else orders[order_idx].dropoff
            total += self._distance.distance_m((lng, lat), target)
            lng, lat = target
        return total

    def _replay_stops(
        self,
        *,
        rider: PlanRider,
        stops: Sequence[tuple[int, str]],
        orders: Sequence[PlanOrder],
        now: datetime,
    ) -> EvaluatedPlan:
        speed = self._config.speed_m_per_minute
        t = _as_utc(now, now)
        lng, lat = rider.position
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
            dist = self._distance.distance_m((lng, lat), target)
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
                lng=float(target[0]),
                lat=float(target[1]),
                eta=t,
                late=per_order_late.get(order_idx, False) if kind == "dropoff" else False,
            )
            per_order_stops[order_idx].append(stop)
            lng, lat = target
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
                reason=(
                    "genetic PDPTW（预计超时）"
                    if per_order_late.get(order_idx, False)
                    else "genetic PDPTW"
                ),
                branch="ga",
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
