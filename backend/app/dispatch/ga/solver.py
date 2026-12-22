"""GeneticPDPTWSolver：分配 + 取送顺序的遗传近似最优（Memetic 增强）。

- 编码：订单→骑手分配 + 全局优先级（解码为 precedence 合法取送路线）
- 适应度：超时单数 × 大权重 + 总配送时长（+ 轻负载惩罚）
- 搜索预算：time_budget_ms / max_evaluations 先到者生效，保证接口低延迟
- 热启动：可注入上一次规划的最优染色体作为种子
- 自适应：最优连续 stagnation_generations 代无改进 → 变异率放大
- Memetic：停滞期与终解对最优染色体做 2-opt/relocation 局部搜索
"""

from __future__ import annotations

import random
import time
from datetime import datetime, timezone
from typing import Optional, Sequence

from app.dispatch.base import DispatchPlanner
from app.dispatch.ga.chromosome import Chromosome
from app.dispatch.ga.config import GeneticConfig
from app.dispatch.ga.evaluator import RouteEvaluator
from app.dispatch.ga.local_search import RouteLocalSearch
from app.dispatch.ga.result import GAPlanResult
from app.dispatch.ga.operators import GeneticOperators
from app.dispatch.geo import DistanceProvider, HaversineDistanceProvider
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider


class GeneticPDPTWSolver(DispatchPlanner):
    """搜索型调度智能体：遗传算法 + 局部搜索混合求解 PDPTW。"""

    def __init__(
        self,
        config: GeneticConfig | None = None,
        *,
        distance: DistanceProvider | None = None,
    ) -> None:
        self._config = config or GeneticConfig()
        self._config.validate()
        self._distance = distance or HaversineDistanceProvider()
        self._evaluator = RouteEvaluator(self._config, distance=self._distance)
        self._local_search = (
            RouteLocalSearch(
                self._distance,
                max_steps=self._config.local_search_max_steps,
            )
            if self._config.local_search_enabled
            else None
        )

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
        warm_chromosome: Chromosome | None = None,
    ) -> list[Assignment]:
        _ = merchants  # 取餐坐标已在 PlanOrder.pickup；保留参数对齐统一接口
        key = (mode or "ga").strip().lower()
        if key not in {"ga", "genetic"}:
            raise ValueError(f"GeneticPDPTWSolver only supports mode ga|genetic, got {mode!r}")
        return self.solve_detailed(
            orders,
            riders,
            mode=key,
            now=now,
            warm_chromosome=warm_chromosome,
        ).assignments

    def solve_detailed(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "ga",
        now: Optional[datetime] = None,
        warm_chromosome: Chromosome | None = None,
    ) -> GAPlanResult:
        _ = merchants
        key = (mode or "ga").strip().lower()
        if key not in {"ga", "genetic"}:
            raise ValueError(f"GeneticPDPTWSolver only supports mode ga|genetic, got {mode!r}")

        started = time.monotonic()
        if not orders or not riders:
            return GAPlanResult(
                assignments=[],
                generations_run=0,
                evaluations=0,
                best_score=0.0,
                initial_best_score=0.0,
                stop_reason="empty",
            )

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

        rng = random.Random(self._config.seed)
        ops = GeneticOperators(rng)
        rider_count = len(riders)
        order_count = len(order_list)

        distances = [
            [
                self._distance.distance_m(order.pickup, rider.position)
                for rider in riders
            ]
            for order in order_list
        ]
        base_loads = [rider.active_load for rider in riders]

        population: list[Chromosome] = []
        warm_used = False
        if (
            warm_chromosome is not None
            and len(warm_chromosome.assignment) == order_count
        ):
            population.append(warm_chromosome)
            warm_used = True
        # 若干启发式个体
        for _ in range(min(4, max(1, self._config.population_size - len(population)))):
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

        evaluations = 0

        def score_of(chrom: Chromosome) -> float:
            nonlocal evaluations
            evaluations += 1
            return self._evaluator.evaluate(
                chrom, order_list, riders, now=clock
            ).fitness.score

        fitness = [score_of(chrom) for chrom in population]
        best_idx = min(range(len(population)), key=lambda i: fitness[i])
        best = population[best_idx]
        initial_best_score = fitness[best_idx]
        best_score = initial_best_score
        score_history = [best_score]

        budget_deadline = (
            started + self._config.time_budget_ms / 1000.0
            if self._config.time_budget_ms is not None
            else None
        )
        max_evals = self._config.max_evaluations
        stop_reason = "generations"

        mutation_rate = self._config.mutation_rate
        stagnation = 0
        mutation_boosts = 0
        generations_run = 0

        for _ in range(self._config.generations):
            if budget_deadline is not None and time.monotonic() >= budget_deadline:
                stop_reason = "time_budget"
                break
            if max_evals is not None and evaluations >= max_evals:
                stop_reason = "max_evaluations"
                break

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
                    rate=mutation_rate,
                )
                child_b = ops.mutate(
                    child_b,
                    rider_count=rider_count,
                    rate=mutation_rate,
                )
                for child in (child_a, child_b):
                    if len(next_pop) >= self._config.population_size:
                        break
                    next_pop.append(child)
                    next_fit.append(score_of(child))

            population = next_pop
            fitness = next_fit
            generations_run += 1
            gen_best = min(range(len(population)), key=lambda i: fitness[i])
            improved = fitness[gen_best] < best_score - 1e-9
            if improved:
                best = population[gen_best]
                best_score = fitness[gen_best]
                stagnation = 0
                mutation_rate = self._config.mutation_rate
            else:
                stagnation += 1
                if stagnation >= self._config.stagnation_generations:
                    mutation_rate = min(
                        0.9, mutation_rate * self._config.stagnation_mutation_boost
                    )
                    mutation_boosts += 1
                    stagnation = 0
            score_history.append(best_score)

            # Memetic：停滞期对当前最优做局部搜索精修（重编码后回灌种群）
            if self._local_search is not None and stagnation == 0 and mutation_boosts > 0:
                polished = self._local_search.improve_chromosome(
                    best,
                    order_list,
                    riders,
                    decode=self._evaluator.decode_routes,
                )
                polished_score = score_of(polished)
                if polished_score < best_score - 1e-9:
                    best, best_score = polished, polished_score
                    fitness[ranked[0]] = min(fitness[ranked[0]], best_score)

        # 终解 polish
        improved_by_ls = False
        if self._local_search is not None:
            polished = self._local_search.improve_chromosome(
                best,
                order_list,
                riders,
                decode=self._evaluator.decode_routes,
            )
            polished_score = score_of(polished)
            if polished_score < best_score - 1e-9:
                best, best_score = polished, polished_score
                improved_by_ls = True

        evaluated = self._evaluator.evaluate(best, order_list, riders, now=clock)
        evaluations += 1
        wall_ms = (time.monotonic() - started) * 1000.0
        return GAPlanResult(
            assignments=list(evaluated.assignments),
            generations_run=generations_run,
            evaluations=evaluations,
            best_score=best_score,
            initial_best_score=initial_best_score,
            score_history=score_history,
            wall_ms=wall_ms,
            improved_by_local_search=improved_by_ls,
            mutation_boosts=mutation_boosts,
            warm_started=warm_used,
            stop_reason=stop_reason,
        )
