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
    # 网格坐标单位 / 分钟（1000×800 示意图上的移动速度）
    speed_units_per_minute: float = 80.0
    pickup_service_minutes: float = 1.0
    dropoff_service_minutes: float = 1.0
    # 负载软惩罚：在手单多的骑手略增成本，鼓励均衡
    load_penalty_per_order: float = 2.0
    seed: int | None = 42

    def validate(self) -> None:
        if self.population_size < 4:
            raise ValueError("population_size must be >= 4")
        if self.generations < 1:
            raise ValueError("generations must be >= 1")
        if self.elite_count < 0 or self.elite_count >= self.population_size:
            raise ValueError("elite_count must be in [0, population_size)")
        if self.speed_units_per_minute <= 0:
            raise ValueError("speed_units_per_minute must be > 0")
        if self.overtime_weight < 0:
            raise ValueError("overtime_weight must be >= 0")
