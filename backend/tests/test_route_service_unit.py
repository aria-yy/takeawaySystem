"""高德路径规划服务单测：解析、缓存、降级（不发起真实 HTTP）。"""

from __future__ import annotations

import pytest

from app.models.enums import OrderStatus, RiderStatus
from app.dispatch.types import Assignment
from app.services.dispatch_service import DispatchService
from app.services.route_service import (
    AMapRouteService,
    RoutePlanResult,
    _parse_amap_route,
)

V5_PAYLOAD = {
    "status": "1",
    "info": "OK",
    "out": {
        "paths": [
            {
                "distance": 1500,
                "duration": 300,
                "steps": [
                    {"path": "114.05,22.53;114.052,22.5305;114.055,22.531"},
                    {"path": "114.055,22.531;114.06,22.532;114.062,22.533"},
                ],
            }
        ]
    },
}

V4_PAYLOAD = {
    "status": "1",
    "data": {
        "paths": [
            {
                "distance": 800,
                "steps": [
                    {"polyline": "114.07,22.535;114.071,22.5355"},
                    {"polyline": "114.071,22.5355;114.072,22.536"},
                ],
            }
        ]
    },
}

TRAFFIC_PAYLOAD = {
    "status": "1",
    "trafficinfo": {
        "evaluation": {"expedite": 40, "congested": 40, "blocked": 20},
    },
}


def fake_fetch(url: str) -> dict:
    """按 URL 分流：交通态势/路径规划各回各的桩数据。"""
    return TRAFFIC_PAYLOAD if "traffic" in url else V5_PAYLOAD


def test_parse_v5_and_v4_shapes() -> None:
    v5 = _parse_amap_route(V5_PAYLOAD)
    assert v5 is not None
    path, distance_m, duration_s = v5
    assert len(path) == 5
    assert path[0] == [114.05, 22.53] and path[-1] == [114.062, 22.533]
    assert distance_m == 1500 and duration_s == 300
    v4 = _parse_amap_route(V4_PAYLOAD)
    assert v4 is not None
    path4, distance4, duration4 = v4
    assert len(path4) == 3
    assert distance4 == 800 and duration4 == 0  # V4 桩未带 duration


def test_parse_rejects_dirty_data() -> None:
    assert _parse_amap_route({"status": "1", "out": {"paths": [{"steps": [{"path": "bad,data"}]}]}}) is None
    assert _parse_amap_route({"status": "0"}) is None


def test_parse_v4_errcode_ok() -> None:
    """v4 骑行接口成功标记是 errcode==0（无 status 字段），必须被接受。"""
    payload = {"errcode": 0, "errmsg": "OK", **V4_PAYLOAD}
    assert _parse_amap_route(payload) is not None


def test_no_key_falls_back_to_straight() -> None:
    svc = AMapRouteService(key="")
    assert svc.enabled is False
    result = svc.plan_leg((114.07, 22.535), (114.08, 22.54))
    assert result.source == "no_key"
    assert len(result.path) == 2


def test_amap_success_and_cache_hit() -> None:
    calls: list[str] = []

    def fetcher(url: str) -> dict:
        calls.append(url)
        return V5_PAYLOAD

    svc = AMapRouteService(key="fake", fetcher=fetcher)
    assert svc.enabled is True
    first = svc.plan_leg((114.05, 22.53), (114.062, 22.533))
    assert first.source == "amap"
    assert first.path[0] == [114.05, 22.53]
    second = svc.plan_leg((114.05, 22.53), (114.062, 22.533))
    assert second.source == "amap"
    assert second.path == first.path
    # 两次规划只有一次真实请求（缓存命中）
    assert len(calls) == 1
    assert "origin=114.050000,22.530000" in calls[0]


def test_plan_leg_accepts_v4_errcode_payload() -> None:
    """v4 骑行响应（errcode==0）应被视为成功并解析出真实路径。"""

    def fetcher(url: str) -> dict:
        return {"errcode": 0, "errmsg": "OK", **V4_PAYLOAD}

    svc = AMapRouteService(key="fake", fetcher=fetcher)
    result = svc.plan_leg((114.07, 22.535), (114.072, 22.536))
    assert result.source == "amap"
    assert len(result.path) == 3
    assert result.distance_m == 800


def test_request_failure_falls_back_to_straight() -> None:
    def fetcher(url: str) -> dict:
        raise TimeoutError("network down")

    svc = AMapRouteService(key="fake", fetcher=fetcher)
    result = svc.plan_leg((114.07, 22.535), (114.08, 22.54))
    assert result.source == "request_failed"
    assert len(result.path) == 2


def test_two_legs_share_merchant_cache() -> None:
    """两名骑手同送一家门店：骑手段各一次，门店→送达点段命中共享缓存。"""
    calls: list[str] = []

    def fetcher(url: str) -> dict:
        calls.append(url)
        return V5_PAYLOAD

    svc = AMapRouteService(key="fake", fetcher=fetcher, cache_ttl_seconds=600)
    merchant = (114.057, 22.5365)
    dropoff = (114.062, 22.54)
    svc.plan_two_legs((114.04, 22.52), merchant, dropoff)
    svc.plan_two_legs((114.08, 22.54), merchant, dropoff)
    # 骑手段 2 次 + 门店段 1 次（第二单命中缓存）
    assert len(calls) == 3


def test_dispatch_falls_back_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """未配置 Key 时 apply_assignments 保持旧 route_points 行为（回归保护）。"""
    from app.dispatch.types import Assignment, RouteStop
    from app.models.enums import OrderStatus, RiderStatus
    from app.services.dispatch_service import DispatchService

    class _FakeSession:
        def __init__(self, rows):
            self._rows = rows

        def scalars(self, stmt):
            return self

        def all(self):
            return self._rows

        def commit(self):
            pass

    class _FakeOrder:
        id = 1
        status = OrderStatus.PENDING_DISPATCH
        progress = 0.0
        eta_at = None
        route_points = None
        pickup_eta_at = None
        pickup_lng = 114.05
        pickup_lat = 22.53
        dropoff_lng = 114.06
        dropoff_lat = 22.54
        required_delivery_at = None

    class _FakeRider:
        id = 10
        lng = 114.055
        lat = 22.532
        status = RiderStatus.IDLE

    order = _FakeOrder()
    service = DispatchService(
        _FakeSession([order, _FakeRider()]),
        route_service=AMapRouteService(key=""),
    )
    assert service._routes.enabled is False
    assignment = Assignment(
        order_id=1,
        rider_id=10,
        sequence=0,
        route_stops=(
            RouteStop(order_id=1, kind="pickup", lng=114.05, lat=22.53),
            RouteStop(order_id=1, kind="dropoff", lng=114.06, lat=22.54),
        ),
    )
    applied = service.apply_assignments([assignment])
    assert applied == 1
    # 旧行为保留：route_points 来自 route_stops，而非直线降级注入
    assert order.route_points == [[114.05, 22.53], [114.06, 22.54]]
    assert order.status == OrderStatus.DELIVERING


def test_apply_with_key_sets_real_stats_and_summary() -> None:
    """配置 Key 时派单写回真实路线：订单带真实路程/耗时，summary 计入 legs。"""

    class _FakeSession:
        def __init__(self, rows):
            self._rows = rows

        def scalars(self, stmt):
            return self

        def all(self):
            return self._rows

        def commit(self):
            pass

    class _FakeOrder:
        id = 1
        status = OrderStatus.PENDING_DISPATCH
        progress = 0.0
        eta_at = None
        route_points = None
        pickup_eta_at = None
        pickup_lng = 114.05
        pickup_lat = 22.53
        dropoff_lng = 114.062
        dropoff_lat = 22.533
        required_delivery_at = None
        real_distance_km = None
        real_duration_minutes = None

    class _FakeRider:
        id = 10
        lng = 114.048
        lat = 22.528
        status = RiderStatus.IDLE

    order = _FakeOrder()
    service = DispatchService(
        _FakeSession([order, _FakeRider()]),
        route_service=AMapRouteService(key="fake", fetcher=fake_fetch),
    )
    assignment = Assignment(order_id=1, rider_id=10, sequence=0)
    applied = service.apply_assignments([assignment])
    assert applied == 1
    assert order.route_points is not None and len(order.route_points) == 9  # 两段 5 点折线首尾相接
    assert order.real_distance_km == 3.0  # 两段各 1500m（V5 桩 distance）
    # 基线 600s = 10min，实时路况系数 1.44（40 畅通/40 缓行/20 严重拥堵加权）
    assert order.real_duration_minutes == round(10 * 1.44, 1)
    assert order.eta_at is not None
    summary = service.route_summary()["real_routes"]
    assert summary["legs_planned"] == 2
    assert summary["legs_failed"] == 0
    assert summary["total_distance_km"] == 3.0
    assert summary["apis"] == ["electricbike"]
    assert summary["traffic_factor"] == 1.44


def test_refresh_real_routes_backfills_pending_preview() -> None:
    """待派单（无骑手）补齐门店→送达点一段真实路线预览。"""

    class _FakeSession:
        """按查询顺序返回批次：refresh 依次查 delivering → pending → riders。"""

        def __init__(self, *batches):
            self._batches = list(batches)

        def scalars(self, stmt):
            return self

        def all(self):
            return self._batches.pop(0) if self._batches else []

        def commit(self):
            pass

    class _FakeOrder:
        id = 5
        status = OrderStatus.PENDING_DISPATCH
        progress = 0.0
        eta_at = None
        route_points = [[114.05, 22.53], [114.062, 22.533]]
        pickup_lng = 114.05
        pickup_lat = 22.53
        dropoff_lng = 114.062
        dropoff_lat = 22.533
        required_delivery_at = None
        real_distance_km = None
        real_duration_minutes = None
        rider_id = None

    order = _FakeOrder()
    service = DispatchService(
        _FakeSession([], [order], []),
        route_service=AMapRouteService(key="fake", fetcher=fake_fetch),
    )
    result = service.refresh_real_routes()
    assert result.assigned == 1
    assert len(order.route_points) == 5
    assert order.real_distance_km == 1.5
    stats = result.agent_stats["real_routes"]
    assert stats["legs_planned"] == 1
    assert stats["legs_failed"] == 0
    assert stats["traffic_factor"] == 1.44
    # 单段基线 1500m/300s → 路况修正后 5min × 1.44
    assert order.real_duration_minutes == round(5 * 1.44, 1)


def test_traffic_factor_parse_and_fallback() -> None:
    """交通态势解析：加权系数、钳制范围、失败回退 1.0。"""
    tile = ["114.09,22.53;114.12,22.55"]
    svc = AMapRouteService(key="fake", fetcher=lambda url: TRAFFIC_PAYLOAD)
    assert svc.traffic_factor(tile) == 1.44  # 1 + 缓行0.4×0.4 + 严重拥堵0.2×1.4
    assert svc.last_traffic()[1] == "amap"
    # 解析失败 → 1.0
    broken = AMapRouteService(key="fake", fetcher=lambda url: {"status": "0"})
    assert broken.traffic_factor(tile) == 1.0
    # 极端拥堵：全部严重拥堵 = 1 + 1×1.4 = 2.4（未超 2.5 钳制）
    jammed = AMapRouteService(
        key="fake",
        fetcher=lambda url: {
            "status": "1",
            "trafficinfo": {"evaluation": {"expedite": 0, "congested": 0, "blocked": 100}},
        },
    )
    assert jammed.traffic_factor(tile) == 2.4


def test_implausible_bicycling_falls_back_to_driving() -> None:
    """骑行路网病态绕行（110m 直线 → 6.4km）时，改用机动车路线参考。"""

    def fake(url: str) -> dict:
        if "bicycling" in url:
            return {"errcode": 0, "data": {"paths": [{"distance": 6463, "steps": [
                {"polyline": "114.0890,22.5230;114.0700,22.5150;114.0885,22.5220"},
            ]}]}}
        if "driving" in url:
            return {"status": "1", "route": {"paths": [{
                "distance": 180,
                "cost": {"duration": 60},
                "steps": [{"polyline": "114.0890,22.5230;114.0887,22.5225;114.0885,22.5220"}],
            }]}}
        return TRAFFIC_PAYLOAD

    svc = AMapRouteService(key="fake", fetcher=fake)
    result = svc.plan_leg((114.0890, 22.5230), (114.0885, 22.5220))
    assert result.api == "driving_ref"
    assert result.source == "amap"
    assert result.distance_m == 180

    # 机动车路线仍病态 → 直线降级
    def all_absurd(url: str) -> dict:
        return fake(url) if "driving" not in url else {
            "status": "1", "route": {"paths": [{
                "distance": 50000, "cost": {"duration": 3600},
                "steps": [{"polyline": "114.0890,22.5230;114.0800,22.5200;114.0885,22.5220"}],
            }]},
        }

    svc2 = AMapRouteService(key="fake", fetcher=all_absurd)
    result2 = svc2.plan_leg((114.0891, 22.5231), (114.0886, 22.5221))
    # 终局策略：全部路网都不合理时取最短的真实路线（骑行 6463 < 机动车 50000），
    # 仅在无 Key / 全部请求失败时才降级直线
    assert result2.api == "bicycling"
    assert result2.distance_m == 6463


def test_route_result_dataclass() -> None:
    result = RoutePlanResult(path=[[114, 22], [115, 22]], distance_m=100, duration_s=0, source="amap")
    assert result.source == "amap"


@pytest.fixture(autouse=True)
def _reset_url_breaker():
    """进程级熔断状态在每个用例前后清空，避免用例间互相污染。"""
    AMapRouteService._broken_urls.clear()
    AMapRouteService._cache.clear()
    AMapRouteService._traffic = None
    yield
    AMapRouteService._broken_urls.clear()
    AMapRouteService._cache.clear()
    AMapRouteService._traffic = None
