"""染色体：订单→骑手分配 + 全局优先级（解码为各骑手取送顺序）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class Chromosome:
    """
    assignment[i] = 第 i 个订单对应的骑手下标（相对本次 plan 的 riders 列表）。
    priority 为 0..n-1 的排列：数值越小越优先插入该骑手路线。
    """

    assignment: tuple[int, ...]
    priority: tuple[int, ...]

    def __post_init__(self) -> None:
        n = len(self.assignment)
        if len(self.priority) != n:
            raise ValueError("assignment and priority must have the same length")
        if n and sorted(self.priority) != list(range(n)):
            raise ValueError("priority must be a permutation of 0..n-1")


def orders_for_rider(chromosome: Chromosome, rider_index: int) -> list[int]:
    """返回分配给某骑手的订单下标，按 priority 升序。"""
    indexed = [
        (chromosome.priority[i], i)
        for i, rider in enumerate(chromosome.assignment)
        if rider == rider_index
    ]
    indexed.sort()
    return [order_idx for _, order_idx in indexed]


def build_stop_sequence(order_indices: Sequence[int]) -> list[tuple[int, str]]:
    """
    将订单序列解码为合法 PD 停靠点：同单取在送前。
    采用「按优先级逐单插入：先取后送」保证 precedence；
    多单时形成 P1,D1,P2,D2… 基线，后续可由近邻重排改进（见 evaluator）。
    """
    stops: list[tuple[int, str]] = []
    for order_idx in order_indices:
        stops.append((order_idx, "pickup"))
        stops.append((order_idx, "dropoff"))
    return stops
