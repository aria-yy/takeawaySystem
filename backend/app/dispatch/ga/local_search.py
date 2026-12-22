"""Memetic 局部搜索：对解码后的骑手路线做 2-opt / relocation 精修。

PDPTW 的取送 precedence 约束（同单 P 先于 D）在候选移动后校验，
违反约束的候选直接丢弃。目标函数为路线总长（米），与适应度中的
时长分量单调一致（速度恒定），因此降路长 ⇔ 降时长。
"""

from __future__ import annotations

from typing import Sequence

from app.dispatch.ga.chromosome import Chromosome, orders_for_rider
from app.dispatch.geo import DistanceProvider

# (order_idx, kind) 停靠序列；kind ∈ {"pickup", "dropoff"}
StopSeq = list[tuple[int, str]]


class RouteLocalSearch:
    """对每条骑手路线做下降式局部搜索（first-accept）。"""

    def __init__(
        self,
        distance: DistanceProvider,
        *,
        max_steps: int = 60,
    ) -> None:
        self._distance = distance
        self._max_steps = max_steps

    # ------------------------------------------------------------------
    # 路线级操作
    # ------------------------------------------------------------------

    def improve_route(
        self,
        stops: StopSeq,
        start: tuple[float, float],
        pickup_of: dict[int, tuple[float, float]],
        dropoff_of: dict[int, tuple[float, float]],
    ) -> StopSeq:
        """2-opt 段反转 + 单点 relocation，下降即接受。"""
        if len(stops) < 3:
            return stops
        best = list(stops)
        best_len = self._length(best, start, pickup_of, dropoff_of)
        steps = 0
        improved = True
        while improved and steps < self._max_steps:
            improved = False
            steps += 1
            n = len(best)
            # 2-opt：反转 [i, j]
            for i in range(n - 1):
                for j in range(i + 1, n):
                    candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                    if not self._precedence_ok(candidate):
                        continue
                    length = self._length(candidate, start, pickup_of, dropoff_of)
                    if length + 1e-9 < best_len:
                        best, best_len = candidate, length
                        improved = True
            # relocation：把一个停靠点移到另一位置
            for i in range(n):
                for j in range(n):
                    if i == j:
                        continue
                    candidate = list(best)
                    stop = candidate.pop(i)
                    candidate.insert(j, stop)
                    if not self._precedence_ok(candidate):
                        continue
                    length = self._length(candidate, start, pickup_of, dropoff_of)
                    if length + 1e-9 < best_len:
                        best, best_len = candidate, length
                        improved = True
        return best

    def _length(
        self,
        stops: Sequence[tuple[int, str]],
        start: tuple[float, float],
        pickup_of: dict[int, tuple[float, float]],
        dropoff_of: dict[int, tuple[float, float]],
    ) -> float:
        cur = start
        total = 0.0
        for order_idx, kind in stops:
            target = pickup_of[order_idx] if kind == "pickup" else dropoff_of[order_idx]
            total += self._distance.distance_m(cur, target)
            cur = target
        return total

    @staticmethod
    def _precedence_ok(stops: Sequence[tuple[int, str]]) -> bool:
        seen_pickup: set[int] = set()
        for order_idx, kind in stops:
            if kind == "pickup":
                seen_pickup.add(order_idx)
            elif order_idx not in seen_pickup:
                return False
        return True

    # ------------------------------------------------------------------
    # 染色体级操作：解码 → 逐骑手精修 → 重编码
    # ------------------------------------------------------------------

    def improve_chromosome(
        self,
        chromosome: Chromosome,
        orders: Sequence,
        riders: Sequence,
        *,
        decode=None,
    ) -> Chromosome:
        """对染色体的每个骑手路线精修后重编码。

        decode: callable(chromosome, orders, riders) -> dict[rider_idx, StopSeq]
            由 RouteEvaluator 提供（保持解码逻辑单一来源）。
        重编码只交换同一骑手订单组内的 priority 值，
        因此不会影响其他骑手的解码顺序。
        """
        if decode is None:
            return chromosome
        routes = decode(chromosome, orders, riders)
        priority = list(chromosome.priority)
        n = len(priority)
        for rider_idx, rider in enumerate(riders):
            stops = routes.get(rider_idx)
            if not stops:
                continue
            order_indices = orders_for_rider(chromosome, rider_idx)
            if len(order_indices) < 2:
                continue
            pickup_of = {i: orders[i].pickup for i in order_indices}
            dropoff_of = {i: orders[i].dropoff for i in order_indices}
            improved = self.improve_route(stops, rider.position, pickup_of, dropoff_of)
            # improved 中订单的首次出现顺序 = 新优先级顺序
            new_order: list[int] = []
            for order_idx, _kind in improved:
                if order_idx not in new_order:
                    new_order.append(order_idx)
            if new_order == order_indices:
                continue
            # 组内 priority 值集合保持不变，升序赋给新顺序
            values = sorted(priority[i] for i in order_indices)
            for value, order_idx in zip(values, new_order):
                priority[order_idx] = value
        return Chromosome(tuple(chromosome.assignment), tuple(priority))
