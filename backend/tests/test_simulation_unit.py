"""地理框架 / 网格降级 / 订单生成器单元测试（不依赖 Postgres）。"""

from __future__ import annotations

from datetime import datetime, timezone

from app.models.enums import OrderStatus
from app.simulation.catalog import SimulationCatalog
from app.simulation.generator import OrderGenerator
from app.simulation.geo import FUTIAN_FRAME, GeoFrame, GeoPoint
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


def test_geo_frame_clamp_and_random() -> None:
    point = FUTIAN_FRAME.clamp(113.0, 23.0)
    assert point.lng == FUTIAN_FRAME.min_lng
    assert point.lat == FUTIAN_FRAME.max_lat
    assert FUTIAN_FRAME.contains(*FUTIAN_FRAME.center().as_tuple())
    rng_pts = [FUTIAN_FRAME.random_point(__import__("random").Random(7)) for _ in range(10)]
    assert all(FUTIAN_FRAME.contains(p.lng, p.lat) for p in rng_pts)
    route = FUTIAN_FRAME.straight_route(GeoPoint(114.07, 22.535), GeoPoint(114.08, 22.54))
    assert route == [[114.07, 22.535], [114.08, 22.54]]


def test_geo_frame_rejects_invalid_bbox() -> None:
    try:
        GeoFrame(min_lng=114.1, max_lng=114.0, min_lat=22.5, max_lat=22.6)
        raise AssertionError("should raise")
    except ValueError:
        pass


def test_order_generator_is_reproducible() -> None:
    generator = OrderGenerator(FUTIAN_FRAME, SimulationCatalog())
    merchants = [(114.0700, 22.5350), (114.1090, 22.5465)]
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
    # 深圳福田真实坐标范围内
    assert all(
        FUTIAN_FRAME.contains(*point)
        for s in first
        for point in s.route_points
    )


def test_order_generator_default_base_is_stable() -> None:
    """未传 base_time 时必须用固定 DEMO 锚点，不能跟墙钟日期走。"""
    generator = OrderGenerator()
    merchants = [(114.0700, 22.5350), (114.0800, 22.5360)]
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
    merchants = [(114.0700, 22.5350), (114.0800, 22.5360)]
    a = generator.generate(seed=1, count=4, merchant_points=merchants)
    b = generator.generate(seed=2, count=4, merchant_points=merchants)
    assert [s.order_no for s in a] != [s.order_no for s in b]


def test_grid_map_dict() -> None:
    payload = GridMap().to_dict()
    assert payload["width"] == 1000.0
    assert payload["height"] == 800.0
    assert payload["px_per_km_step"] == 90.0


def test_geo_frame_dict() -> None:
    payload = FUTIAN_FRAME.to_dict()
    assert payload["min_lng"] < payload["max_lng"]
    assert payload["min_lat"] < payload["max_lat"]
