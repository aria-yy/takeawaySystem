"""遗传算法超参与仿真常数。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GeneticConfig:
    """可复现实验用的默认配置；超时权重远大于时长。"""

    population_size: int = 48
    generations: int = 80
    elite_count: int = 4
    tournament_size: int = 3
    crossover_rate: float = 0.85
    mutation_rate: float = 0.25
    overtime_weight: float = 10_000.0
    # 骑手平均行驶速度（米/分钟）≈ 21 km/h 电驴市区速度
    speed_m_per_minute: float = 350.0
    pickup_service_minutes: float = 1.0
    dropoff_service_minutes: float = 1.0
    # 负载软惩罚：在手单多的骑手略增成本，鼓励均衡
    load_penalty_per_order: float = 2.0
    seed: int | None = 42

    # ---- 搜索预算（先到者生效；None 表示不限制）----
    # 单次 plan 的墙钟预算（毫秒），保证 /api/dispatch/run 低延迟
    time_budget_ms: int | None = 2000
    # 最大适应度评估次数
    max_evaluations: int | None = None

    # ---- 自适应算子 ----
    # 最优解连续多少代无改进后提升变异率
    stagnation_generations: int = 8
    # 停滞时变异率放大倍数
    stagnation_mutation_boost: float = 2.0

    # ---- Memetic 局部搜索 ----
    # 是否启用 2-opt/relocation 局部搜索精修
    local_search_enabled: bool = True
    # 局部搜索单次最大迭代步数
    local_search_max_steps: int = 60

    def validate(self) -> None:
        if self.population_size < 4:
            raise ValueError("population_size must be >= 4")
        if self.generations < 1:
            raise ValueError("generations must be >= 1")
        if self.elite_count < 0 or self.elite_count >= self.population_size:
            raise ValueError("elite_count must be in [0, population_size)")
        if self.speed_m_per_minute <= 0:
            raise ValueError("speed_m_per_minute must be > 0")
        if self.overtime_weight < 0:
            raise ValueError("overtime_weight must be >= 0")
        if self.time_budget_ms is not None and self.time_budget_ms <= 0:
            raise ValueError("time_budget_ms must be > 0 or None")
        if self.max_evaluations is not None and self.max_evaluations <= 0:
            raise ValueError("max_evaluations must be > 0 or None")
        if self.stagnation_generations < 1:
            raise ValueError("stagnation_generations must be >= 1")
        if self.stagnation_mutation_boost < 1.0:
            raise ValueError("stagnation_mutation_boost must be >= 1.0")
        if self.local_search_max_steps < 1:
            raise ValueError("local_search_max_steps must be >= 1")
