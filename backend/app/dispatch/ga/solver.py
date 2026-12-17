"""GeneticPDPTWSolver：分配 + 取送顺序的遗传近似最优。"""

from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.ga.chromosome import Chromosome
from app.dispatch.ga.config import GeneticConfig
from app.dispatch.ga.evaluator import RouteEvaluator
from app.dispatch.ga.operators import GeneticOperators
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider


class GeneticPDPTWSolver(DispatchPlanner):
    """
    搜索型调度：染色体编码「订单→骑手」与优先级（插入序）；
    解码为 precedence 合法取送路线；适应度 = 超时单数 × 大权重 + 总配送时长（+ 轻负载惩罚）。
    """

    def __init__(self, config: GeneticConfig | None = None) -> None:
        self._config = config or GeneticConfig()
        self._config.validate()
        self._evaluator = RouteEvaluator(self._config)

    @property
    def config(self) -> GeneticConfig:
        return self._config

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "ga",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        _ = merchants  # 取餐坐标已在 PlanOrder.pickup；保留参数对齐统一接口
        key = (mode or "ga").strip().lower()
        if key not in {"ga", "genetic"}:
            raise ValueError(f"GeneticPDPTWSolver only supports mode ga|genetic, got {mode!r}")

        if not orders or not riders:
            return []

        clock = now or datetime.now(timezone.utc)
        if clock.tzinfo is None:
            clock = clock.replace(tzinfo=timezone.utc)

        # 紧急单靠前，利于启发式种子与解码
        indexed = sorted(
            enumerate(orders),
            key=lambda pair: (
                pair[1].due_at is None,
                pair[1].due_at or clock,
                pair[1].id,
            ),
        )
        order_list = [item for _, item in indexed]
        # 记录重排后的下标映射仅用于内部；Assignment 用 order.id

        rng = random.Random(self._config.seed)
        ops = GeneticOperators(rng)
        rider_count = len(riders)
        order_count = len(order_list)

        distances = [
            [
                math.hypot(
                    order.pickup[0] - rider.position[0],
                    order.pickup[1] - rider.position[1],
                )
                for rider in riders
            ]
            for order in order_list
        ]
        base_loads = [rider.active_load for rider in riders]

        population: list[Chromosome] = []
        # 若干启发式个体
        for _ in range(min(4, self._config.population_size)):
            population.append(
                ops.seed_greedy_chromosome(
                    order_count,
                    rider_count,
                    distances,
                    list(base_loads),
                )
            )
        while len(population) < self._config.population_size:
            population.append(ops.random_chromosome(order_count, rider_count))

        def score_of(chrom: Chromosome) -> float:
            return self._evaluator.evaluate(
                chrom, order_list, riders, now=clock
            ).fitness.score

        fitness = [score_of(chrom) for chrom in population]
        best_idx = min(range(len(population)), key=lambda i: fitness[i])
        best = population[best_idx]
        best_score = fitness[best_idx]

        for _ in range(self._config.generations):
            ranked = sorted(range(len(population)), key=lambda i: fitness[i])
            next_pop: list[Chromosome] = []
            next_fit: list[float] = []

            for elite_i in ranked[: self._config.elite_count]:
                next_pop.append(population[elite_i])
                next_fit.append(fitness[elite_i])

            while len(next_pop) < self._config.population_size:
                parent_a = ops.tournament(
                    population, fitness, k=self._config.tournament_size
                )
                parent_b = ops.tournament(
                    population, fitness, k=self._config.tournament_size
                )
                if rng.random() < self._config.crossover_rate:
                    child_a, child_b = ops.crossover(
                        parent_a, parent_b, rider_count=rider_count
                    )
                else:
                    child_a, child_b = parent_a, parent_b
                child_a = ops.mutate(
                    child_a,
                    rider_count=rider_count,
                    rate=self._config.mutation_rate,
                )
                child_b = ops.mutate(
                    child_b,
                    rider_count=rider_count,
                    rate=self._config.mutation_rate,
                )
                for child in (child_a, child_b):
                    if len(next_pop) >= self._config.population_size:
                        break
                    next_pop.append(child)
                    next_fit.append(score_of(child))

            population = next_pop
            fitness = next_fit
            gen_best = min(range(len(population)), key=lambda i: fitness[i])
            if fitness[gen_best] < best_score:
                best = population[gen_best]
                best_score = fitness[gen_best]

        evaluated = self._evaluator.evaluate(best, order_list, riders, now=clock)
        return list(evaluated.assignments)
