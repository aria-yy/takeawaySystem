"""遗传 PDPTW 调度：无数据库单测。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.ga.chromosome import Chromosome, build_stop_sequence, orders_for_rider
from app.dispatch.ga.evaluator import RouteEvaluator
from app.dispatch.greedy import GreedyPlanner
from app.dispatch.rules import RulesPlanner
from app.dispatch.types import PlanOrder, PlanRider
from app.services.dispatch_service import DispatchService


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
            pickup=(100.0, 100.0),
            dropoff=(140.0, 100.0),
            ready_at=now,
            due_at=now + timedelta(minutes=20),
        ),
        PlanOrder(
            id=2,
            order_no="B",
            pickup=(800.0, 600.0),
            dropoff=(860.0, 620.0),
            ready_at=now,
            due_at=now + timedelta(minutes=20),
        ),
    ]


def _riders_two() -> list[PlanRider]:
    return [
        PlanRider(id=10, name="东骑手", position=(120.0, 110.0), active_load=0),
        PlanRider(id=11, name="西骑手", position=(790.0, 590.0), active_load=0),
    ]


def test_chromosome_priority_orders_for_rider() -> None:
    chrom = Chromosome(assignment=(0, 1, 0), priority=(2, 0, 1))
    assert orders_for_rider(chrom, 0) == [2, 0]
    assert orders_for_rider(chrom, 1) == [1]


def test_build_stop_sequence_respects_precedence() -> None:
    stops = build_stop_sequence([0, 1])
    assert stops == [(0, "pickup"), (0, "dropoff"), (1, "pickup"), (1, "dropoff")]


def test_evaluator_marks_overtime_when_due_impossible() -> None:
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    orders = [
        PlanOrder(
            id=1,
            order_no="late",
            pickup=(0.0, 0.0),
            dropoff=(900.0, 0.0),
            ready_at=now,
            due_at=now + timedelta(minutes=1),
        )
    ]
    riders = [PlanRider(id=1, name="r", position=(0.0, 0.0))]
    chrom = Chromosome(assignment=(0,), priority=(0,))
    config = GeneticConfig(speed_units_per_minute=50.0, overtime_weight=10_000.0)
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
            speed_units_per_minute=80.0,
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
            pickup=(0.0, 0.0),
            dropoff=(200.0, 0.0),
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
        PlanOrder(
            id=2,
            order_no="B",
            pickup=(10.0, 0.0),
            dropoff=(10.0, 200.0),
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
        PlanOrder(
            id=3,
            order_no="C",
            pickup=(20.0, 0.0),
            dropoff=(20.0, 100.0),
            ready_at=now,
            due_at=now + timedelta(minutes=60),
        ),
    ]
    riders = [PlanRider(id=1, name="r", position=(0.0, 0.0))]
    config = GeneticConfig(speed_units_per_minute=80.0)
    evaluator = RouteEvaluator(config)
    score_a = evaluator.evaluate(
        Chromosome(assignment=(0, 0, 0), priority=(0, 1, 2)),
        orders,
        riders,
        now=now,
    ).fitness.score
    score_b = evaluator.evaluate(
        Chromosome(assignment=(0, 0, 0), priority=(2, 1, 0)),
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
