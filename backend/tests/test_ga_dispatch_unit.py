"""遗传 PDPTW 调度：无数据库单测（地理坐标 GCJ-02 语义）。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.ga.chromosome import Chromosome, build_stop_sequence, orders_for_rider
from app.dispatch.ga.evaluator import RouteEvaluator
from app.dispatch.geo import HaversineDistanceProvider
from app.dispatch.greedy import GreedyPlanner
from app.dispatch.rules import RulesPlanner
from app.dispatch.types import PlanOrder, PlanRider
from app.services.dispatch_service import DispatchService

# 华强北（东）与上下沙（西）两个锚点，偏移量 0.001° lng ≈ 100 米
EAST = (114.0800, 22.5400)
WEST = (114.0400, 22.5200)


def _service_for_plan(config: GeneticConfig) -> DispatchService:
    """Build a DispatchService usable for pure plan() without a DB session."""
    service = DispatchService.__new__(DispatchService)
    service._genetic_config = config
    service._rules = RulesPlanner()
    service._greedy = GreedyPlanner()
    return service


def _orders_two_tight() -> list[PlanOrder]:
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    return [
        PlanOrder(
            id=1,
            order_no="A",
            pickup=(114.0790, 22.5410),
            dropoff=(114.0760, 22.5390),
            ready_at=now,
            due_at=now + timedelta(minutes=20),
        ),
        PlanOrder(
            id=2,
            order_no="B",
            pickup=(114.0410, 22.5210),
            dropoff=(114.0390, 22.5195),
            ready_at=now,
            due_at=now + timedelta(minutes=20),
        ),
    ]


def _riders_two() -> list[PlanRider]:
    return [
        PlanRider(id=10, name="东骑手", position=EAST, active_load=0),
        PlanRider(id=11, name="西骑手", position=WEST, active_load=0),
    ]


def test_chromosome_priority_orders_for_rider() -> None:
    chrom = Chromosome(assignment=(0, 1, 0), priority=(2, 0, 1))
    assert orders_for_rider(chrom, 0) == [2, 0]
    assert orders_for_rider(chrom, 1) == [1]


def test_build_stop_sequence_respects_precedence() -> None:
    stops = build_stop_sequence([0, 1])
    assert stops == [(0, "pickup"), (0, "dropoff"), (1, "pickup"), (1, "dropoff")]


def test_haversine_sanity() -> None:
    """华强北 → 市民中心约 1.5 km 量级；路线系数后更大。"""
    provider = HaversineDistanceProvider(road_factor=1.0)
    plain = provider.distance_m((114.1090, 22.5465), (114.0575, 22.5470))
    assert 4_000.0 < plain < 6_500.0  # ≈5km 直线
    assert provider.distance_m((114.0, 22.0), (114.0, 22.0)) == 0.0


def test_evaluator_marks_overtime_when_due_impossible() -> None:
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = [
        PlanOrder(
            id=1,
            order_no="late",
            pickup=(114.0400, 22.5200),
            dropoff=(114.1100, 22.5500),  # 跨区约 8 km
            ready_at=now,
            due_at=now + timedelta(minutes=1),
        )
    ]
    riders = [PlanRider(id=1, name="r", position=(114.0400, 22.5200))]
    chrom = Chromosome(assignment=(0,), priority=(0,))
    config = GeneticConfig(speed_m_per_minute=50.0, overtime_weight=10_000.0)
    result = RouteEvaluator(config).evaluate(chrom, orders, riders, now=now)
    assert result.fitness.overtime_count == 1
    assert result.fitness.score >= 10_000.0
    assert result.assignments[0].overdue is True


def test_genetic_solver_assigns_all_orders() -> None:
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    solver = GeneticPDPTWSolver(
        GeneticConfig(
            population_size=20,
            generations=25,
            elite_count=2,
            seed=7,
        )
    )
    assignments = solver.plan(_orders_two_tight(), _riders_two(), mode="ga", now=now)
    assert len(assignments) == 2
    assert {a.order_id for a in assignments} == {1, 2}
    assert {a.rider_id for a in assignments} <= {10, 11}


def test_genetic_prefers_split_to_reduce_overtime() -> None:
    """两单分居两端时，合理解应分给两名近邻骑手，避免一人跑断腿超时。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    solver = GeneticPDPTWSolver(
        GeneticConfig(
            population_size=32,
            generations=40,
            elite_count=3,
            seed=11,
            overtime_weight=10_000.0,
            speed_m_per_minute=350.0,
        )
    )
    assignments = solver.plan(_orders_two_tight(), _riders_two(), mode="ga", now=now)
    by_order = {a.order_id: a.rider_id for a in assignments}
    # 东单→东骑手、西单→西骑手
    assert by_order[1] == 10
    assert by_order[2] == 11
    assert all(not a.overdue for a in assignments)


def test_dispatch_service_plan_modes_without_db() -> None:
    """DispatchService.plan 在无 session 调用路径：测 rules/greedy/ga 均可。"""
    service = _service_for_plan(
        GeneticConfig(population_size=12, generations=8, seed=1)
    )
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = _orders_two_tight()
    riders = _riders_two()

    ga = service.plan(orders, riders, mode="ga", now=now)
    rules = service.plan(orders, riders, mode="rules", now=now)
    greedy = service.plan(orders, riders, mode="greedy", now=now)

    assert len(ga) == 2
    assert len(rules) == 2
    assert len(greedy) == 2
    assert {a.order_id for a in greedy} == {1, 2}


def test_empty_inputs_return_empty() -> None:
    solver = GeneticPDPTWSolver(GeneticConfig(population_size=8, generations=2, seed=0))
    assert solver.plan([], _riders_two()) == []
    assert solver.plan(_orders_two_tight(), []) == []


def test_priority_genes_affect_fitness() -> None:
    """同分配、不同 priority 必须能改变路线成本（回归：近邻解码曾丢掉排列）。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = [
        PlanOrder(
            id=1,
            order_no="A",
            pickup=(114.0700, 22.5350),
            dropoff=(114.0760, 22.5350),  # 东
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
        PlanOrder(
            id=2,
            order_no="B",
            pickup=(114.0702, 22.5351),
            dropoff=(114.0650, 22.5352),  # 西
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
        PlanOrder(
            id=3,
            order_no="C",
            pickup=(114.0704, 22.5352),
            dropoff=(114.0705, 22.5410),  # 北
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
    ]
    riders = [PlanRider(id=1, name="r", position=(114.0700, 22.5350))]
    config = GeneticConfig(speed_m_per_minute=350.0)
    evaluator = RouteEvaluator(config)
    score_a = evaluator.evaluate(
        Chromosome(assignment=(0, 0, 0), priority=(0, 1, 2)),
        orders,
        riders,
        now=now,
    ).fitness.score
    score_b = evaluator.evaluate(
        Chromosome(assignment=(0, 0, 0), priority=(1, 2, 0)),
        orders,
        riders,
        now=now,
    ).fitness.score
    assert score_a != score_b


def test_plan_mode_aliases_genetic() -> None:
    service = _service_for_plan(GeneticConfig(population_size=8, generations=3, seed=3))
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    via_ga = service.plan(_orders_two_tight(), _riders_two(), mode="ga", now=now)
    via_genetic = service.plan(
        _orders_two_tight(), _riders_two(), mode="genetic", now=now
    )
    assert len(via_ga) == len(via_genetic) == 2


# ---------------------------------------------------------------------------
# Memetic 局部搜索 / 时间预算 / 热启动 / 收敛统计
# ---------------------------------------------------------------------------


def test_local_search_never_increases_score() -> None:
    """终解 polish 必须不劣于未启用局部搜索的解（同 seed 同实例）。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = [
        PlanOrder(
            id=i + 1,
            order_no=f"O{i + 1}",
            pickup=(114.0600 + i * 0.004, 22.5300 + (i % 3) * 0.003),
            dropoff=(114.0450 + (i % 4) * 0.005, 22.5200 + i * 0.002),
            ready_at=now,
            due_at=now + timedelta(minutes=30 + i * 5),
        )
        for i in range(8)
    ]
    riders = [
        PlanRider(id=1, name="r1", position=(114.0550, 22.5350), active_load=0),
        PlanRider(id=2, name="r2", position=(114.0700, 22.5280), active_load=0),
    ]
    base = GeneticConfig(
        population_size=24,
        generations=30,
        elite_count=3,
        seed=42,
        local_search_enabled=False,
    )
    memetic = GeneticConfig(
        population_size=24,
        generations=30,
        elite_count=3,
        seed=42,
        local_search_enabled=True,
    )
    plain = GeneticPDPTWSolver(base).solve_detailed(
        orders, riders, mode="ga", now=now
    )
    hybrid = GeneticPDPTWSolver(memetic).solve_detailed(
        orders, riders, mode="ga", now=now
    )
    assert hybrid.best_score <= plain.best_score + 1e-6
    assert len(hybrid.assignments) == len(orders)


def test_time_budget_stops_early() -> None:
    """time_budget_ms 生效时提前停止，且 stop_reason 记录为 time_budget。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = _orders_two_tight()
    riders = _riders_two()
    config = GeneticConfig(
        population_size=40,
        generations=500,
        seed=5,
        time_budget_ms=5,
    )
    result = GeneticPDPTWSolver(config).solve_detailed(
        orders, riders, mode="ga", now=now
    )
    assert result.stop_reason == "time_budget"
    assert result.generations_run < 500
    assert result.wall_ms < 5_000.0


def test_max_evaluations_stops_early() -> None:
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    config = GeneticConfig(
        population_size=16,
        generations=200,
        seed=5,
        max_evaluations=30,
    )
    result = GeneticPDPTWSolver(config).solve_detailed(
        _orders_two_tight(), _riders_two(), mode="ga", now=now
    )
    assert result.stop_reason == "max_evaluations"
    # 预算按代检查：溢出 ≤ 一代的子代评估数 + 终解评估
    assert result.evaluations <= 30 + 16 + 4


def test_warm_start_chromosome_is_used() -> None:
    """注入与最优解一致的 warm 染色体后，warm_started 应为 True。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = _orders_two_tight()
    riders = _riders_two()
    warm = Chromosome(assignment=(0, 1), priority=(0, 1))
    result = GeneticPDPTWSolver(
        GeneticConfig(population_size=16, generations=10, seed=9)
    ).solve_detailed(orders, riders, mode="ga", now=now, warm_chromosome=warm)
    assert result.warm_started is True
    assert len(result.assignments) == 2


def test_solve_detailed_reports_convergence() -> None:
    """收敛统计齐全：score_history 单调不增、统计字段可序列化。"""
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    config = GeneticConfig(population_size=24, generations=40, seed=3)
    result = GeneticPDPTWSolver(config).solve_detailed(
        _orders_two_tight(), _riders_two(), mode="ga", now=now
    )
    assert result.generations_run == 40
    # 每代评估子代（pop - elite）个
    assert result.evaluations >= 40 * (24 - 4)
    assert result.score_history[0] == result.initial_best_score
    assert result.score_history[-1] == result.best_score
    assert all(
        later <= earlier + 1e-9
        for earlier, later in zip(result.score_history, result.score_history[1:])
    )
    stats = result.to_dict()
    assert stats["stop_reason"] == "generations"
    assert stats["evaluations"] == result.evaluations
