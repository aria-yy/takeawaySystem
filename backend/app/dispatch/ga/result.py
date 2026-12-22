"""GA 求解过程统计（供 API agent_stats 与报告 16.6 性能评估）。"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.dispatch.types import Assignment


@dataclass
class GAPlanResult:
    """一次遗传求解的完整产物：指派结果 + 收敛统计。"""

    assignments: list[Assignment]
    generations_run: int
    evaluations: int
    best_score: float
    initial_best_score: float
    score_history: list[float] = field(default_factory=list)
    wall_ms: float = 0.0
    # 终解经局部搜索精修后是否进一步下降
    improved_by_local_search: bool = False
    # 停滞触发的自适应变异次数
    mutation_boosts: int = 0
    # 热启动种子是否成为（或改进过）最优
    warm_started: bool = False
    # 提前终止原因：generations | time_budget | max_evaluations
    stop_reason: str = "generations"

    def to_dict(self) -> dict:
        return {
            "generations_run": self.generations_run,
            "evaluations": self.evaluations,
            "best_score": round(self.best_score, 2),
            "initial_best_score": round(self.initial_best_score, 2),
            "improvement_pct": (
                round(
                    (self.initial_best_score - self.best_score)
                    / max(self.initial_best_score, 1e-9)
                    * 100,
                    1,
                )
                if self.initial_best_score > 0
                else 0.0
            ),
            "score_history": [round(s, 2) for s in self.score_history],
            "wall_ms": round(self.wall_ms, 1),
            "improved_by_local_search": self.improved_by_local_search,
            "mutation_boosts": self.mutation_boosts,
            "warm_started": self.warm_started,
            "stop_reason": self.stop_reason,
        }
