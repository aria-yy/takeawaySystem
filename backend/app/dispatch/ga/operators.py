"""选择、交叉、变异算子。"""

from __future__ import annotations

import random
from typing import Sequence

from app.dispatch.ga.chromosome import Chromosome


class GeneticOperators:
    """种群遗传算子（锦标赛 / 均匀分配交叉 / OX 优先级 / 变异）。"""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng

    def tournament(
        self,
        population: Sequence[Chromosome],
        fitness: Sequence[float],
        *,
        k: int,
    ) -> Chromosome:
        if not population:
            raise ValueError("empty population")
        k = max(1, min(k, len(population)))
        picks = self._rng.sample(range(len(population)), k)
        best = min(picks, key=lambda idx: fitness[idx])
        return population[best]

    def crossover(
        self,
        parent_a: Chromosome,
        parent_b: Chromosome,
        *,
        rider_count: int,
    ) -> tuple[Chromosome, Chromosome]:
        child_a_assign = list(parent_a.assignment)
        child_b_assign = list(parent_b.assignment)
        for i in range(len(child_a_assign)):
            if self._rng.random() < 0.5:
                child_a_assign[i], child_b_assign[i] = child_b_assign[i], child_a_assign[i]
        # 钳制到合法骑手下标（防御性）
        child_a_assign = [idx % rider_count for idx in child_a_assign]
        child_b_assign = [idx % rider_count for idx in child_b_assign]

        child_a_prio = self._order_crossover(parent_a.priority, parent_b.priority)
        child_b_prio = self._order_crossover(parent_b.priority, parent_a.priority)
        return (
            Chromosome(tuple(child_a_assign), tuple(child_a_prio)),
            Chromosome(tuple(child_b_assign), tuple(child_b_prio)),
        )

    def mutate(
        self,
        chromosome: Chromosome,
        *,
        rider_count: int,
        rate: float,
    ) -> Chromosome:
        assignment = list(chromosome.assignment)
        priority = list(chromosome.priority)
        n = len(assignment)
        if n == 0 or rider_count <= 0:
            return chromosome

        if self._rng.random() < rate:
            i = self._rng.randrange(n)
            assignment[i] = self._rng.randrange(rider_count)

        if n >= 2 and self._rng.random() < rate:
            i, j = self._rng.sample(range(n), 2)
            priority[i], priority[j] = priority[j], priority[i]

        if self._rng.random() < rate * 0.5:
            # 整单改派到负载可能不同的骑手
            i = self._rng.randrange(n)
            assignment[i] = self._rng.randrange(rider_count)

        return Chromosome(tuple(assignment), tuple(priority))

    def random_chromosome(self, order_count: int, rider_count: int) -> Chromosome:
        if order_count < 0 or rider_count <= 0:
            raise ValueError("invalid sizes for random_chromosome")
        assignment = tuple(self._rng.randrange(rider_count) for _ in range(order_count))
        priority = list(range(order_count))
        self._rng.shuffle(priority)
        return Chromosome(assignment, tuple(priority))

    def seed_greedy_chromosome(
        self,
        order_count: int,
        rider_count: int,
        distances: Sequence[Sequence[float]],
        loads: Sequence[int],
    ) -> Chromosome:
        """启发式种子：就近 + 轻负载，利于早期压超时。"""
        assignment = [0] * order_count
        running_loads = list(loads)
        for i in range(order_count):
            best_r = 0
            best_key = None
            for r in range(rider_count):
                key = (running_loads[r], distances[i][r], r)
                if best_key is None or key < best_key:
                    best_key = key
                    best_r = r
            assignment[i] = best_r
            running_loads[best_r] += 1
        priority = list(range(order_count))
        # 紧急单（调用方已按 due 排好时）靠前；此处保持输入序并轻微扰动
        if order_count >= 2:
            swap = min(2, order_count - 1)
            for _ in range(swap):
                i, j = self._rng.sample(range(order_count), 2)
                priority[i], priority[j] = priority[j], priority[i]
        return Chromosome(tuple(assignment), tuple(priority))

    def _order_crossover(
        self,
        parent_a: Sequence[int],
        parent_b: Sequence[int],
    ) -> list[int]:
        n = len(parent_a)
        if n == 0:
            return []
        if n == 1:
            return [parent_a[0]]
        left, right = sorted(self._rng.sample(range(n), 2))
        child = [-1] * n
        child[left : right + 1] = list(parent_a[left : right + 1])
        filled = set(child[left : right + 1])
        pos = (right + 1) % n
        for gene in list(parent_b[right + 1 :]) + list(parent_b[: right + 1]):
            if gene in filled:
                continue
            child[pos] = gene
            filled.add(gene)
            pos = (pos + 1) % n
        return child
