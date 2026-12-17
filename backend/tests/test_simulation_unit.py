"""网格仿真与订单生成器单元测试（不依赖 Postgres）。"""

from __future__ import annotations

from datetime import datetime, timezone

from app.models.enums import OrderStatus
from app.simulation.catalog import SimulationCatalog
from app.simulation.generator import OrderGenerator
from app.simulation.grid import GridMap, GridPoint


def test_grid_clamp_and_distance() -> None:
    grid = GridMap(width=1000, height=800, margin=40)
    clamped = grid.clamp(-10, 900)
    assert clamped.x == 40
    assert clamped.y == 760
    assert grid.contains(500, 400)
    assert not grid.contains(1200, 10)
    a = GridPoint(0, 0)
    b = GridPoint(90, 0)
    assert grid.distance_km(a, b) == 0.1
    route = grid.straight_route(a, b)
    assert route == [[0.0, 0.0], [90.0, 0.0]]


def test_order_generator_is_reproducible() -> None:
    generator = OrderGenerator(GridMap(), SimulationCatalog())
    merchants = [(235.0, 554.0), (283.0, 198.0)]
    base = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)
    first = generator.generate(
        seed=42,
        count=5,
        merchant_points=merchants,
        base_time=base,
    )
    second = generator.generate(
        seed=42,
        count=5,
        merchant_points=merchants,
        base_time=base,
    )
    assert len(first) == 5
    assert first == second
    assert all(len(s.route_points) == 2 for s in first)
    assert all(s.status in OrderStatus for s in first)


def test_order_generator_default_base_is_stable() -> None:
    """未传 base_time 时必须用固定 DEMO 锚点，不能跟墙钟日期走。"""
    generator = OrderGenerator()
    merchants = [(100.0, 100.0), (200.0, 200.0)]
    first = generator.generate(seed=42, count=4, merchant_points=merchants)
    second = generator.generate(seed=42, count=4, merchant_points=merchants)
    assert first == second
    assert all(
        s.required_delivery_at.date() == OrderGenerator.DEMO_BASE_UTC.date()
        for s in first
    )
    assert all(
        OrderGenerator.DEMO_BASE_UTC
        < s.required_delivery_at
        <= OrderGenerator.DEMO_BASE_UTC.replace(hour=5, minute=30)
        for s in first
    )


def test_order_generator_different_seeds_diverge() -> None:
    generator = OrderGenerator()
    merchants = [(100.0, 100.0), (200.0, 200.0)]
    a = generator.generate(seed=1, count=4, merchant_points=merchants)
    b = generator.generate(seed=2, count=4, merchant_points=merchants)
    assert [s.order_no for s in a] != [s.order_no for s in b]


def test_grid_map_dict() -> None:
    payload = GridMap().to_dict()
    assert payload["width"] == 1000.0
    assert payload["height"] == 800.0
    assert payload["px_per_km_step"] == 90.0
