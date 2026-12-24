"""高德真实路径规划服务（展示层），带缓存与直线降级。

设计定位（对应报告 16.4 / 16.7）：
- 智能体**决策层**（GA 适应度评估）使用自包含 Haversine 模型，不发起任何 HTTP 调用；
- **路线落地层**在派单写回时，对最终指派的「骑手当前位置 → 门店 → 送达点」两段
  调用高德 Web 服务「骑行路径规划」API（真实路网 + 非机动车道 + 耗时最优先）；
- 结果按 (from, to) 做 TTL 缓存，保护个人开发者配额；
- 未配置 Key、请求失败或响应不可解析时，降级为直线折线（`source="straight"`），
  派单流程永不因路径规划失败而中断。

接口说明：默认使用 v4 骑行路径规划（`/v4/direction/bicycling`，个人开发者可用）；
v5「电动车路径规划」对部分账号返回 RESOURCE_UNAVAILABLE，故不作为默认，
但解析层同时兼容两者。
"""

from __future__ import annotations

import json
import logging
import math
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

# 高德 Web 服务：优先电动车路径规划（贴合外卖电驴场景），
# 账号未开通该资源（RESOURCE_UNAVAILABLE）时自动回退 v4 骑行路径规划。
ELECTRICBIKE_URL = "https://restapi.amap.com/v5/direction/electricbike"
DEFAULT_DIRECTION_URL = "https://restapi.amap.com/v4/direction/bicycling"
# 骑行路网出现病态绕行（城中村禁行迂回等）时的机动车路线参考
DRIVING_URL = "https://restapi.amap.com/v5/direction/driving"
# 上述路网均病态时的最终兜底：步行路网（骑手推车穿巷，人行道/小区路连通）
WALKING_URL = "https://restapi.amap.com/v3/direction/walking"
# 实时交通态势（矩形区域），用于把实时路况折算成耗时系数
TRAFFIC_URL = "https://restapi.amap.com/v3/traffic/status/rectangle"

# 病态绕行判定：路线距离超过直线 × 2.5 且超余量 > 1500m 视为不合理
DETOUR_RATIO_LIMIT = 2.5
DETOUR_EXTRA_LIMIT_M = 1500.0

LngLat = tuple[float, float]


@dataclass(frozen=True)
class RoutePlanResult:
    """一段路径规划结果。

    path 为 [[lng, lat], ...] 折线；source 说明来源：
    - "amap"：高德真实路网路径（api 字段记录实际使用的接口）
    - "straight"：直线降级（无 Key / 失败 / 不可解析）
    """

    path: list[list[float]]
    distance_m: float
    duration_s: float
    source: str
    api: str = ""


def _haversine_m(a: LngLat, b: LngLat) -> float:
    """局部 Haversine（米），仅供直线降级估算，复用 geo 语义但不引入依赖环。"""
    lat1, lat2 = math.radians(a[1]), math.radians(b[1])
    dlng = math.radians(b[0] - a[0])
    dlat = lat2 - lat1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2.0 * 6_371_008.8 * math.asin(min(1.0, math.sqrt(h)))


def _parse_amap_route(payload: dict) -> Optional[tuple[list[list[float]], float, float]]:
    """从 v5 electricbike / v4 bicycling / v5 driving 响应解析（折线, 距离米, 耗时秒）。

    v5: out.paths[].steps[].path, distance/duration 在 path 级
    v4: data.paths[].steps[].polyline, distance/duration 在 path 级
    v5 driving: route.paths[].steps[].polyline, duration 在 path.cost.duration
    折线统一按 "lng,lat;lng,lat" 解析并首尾相接。
    """
    candidates: list[list] = []
    containers = []
    out = payload.get("out") if isinstance(payload.get("out"), dict) else None
    data = payload.get("data") if isinstance(payload.get("data"), dict) else None
    route = payload.get("route") if isinstance(payload.get("route"), dict) else None
    for container in (out, data, route):
        if container:
            containers.append(container)
    distance_m = 0.0
    duration_s = 0.0
    for container in containers:
        for path_item in container.get("paths") or []:
            try:
                distance_m += float(path_item.get("distance") or 0)
            except (TypeError, ValueError):
                pass
            cost = path_item.get("cost") or {}
            try:
                duration_s += float(path_item.get("duration") or cost.get("duration") or 0)
            except (TypeError, ValueError):
                pass
            for step in path_item.get("steps") or []:
                raw = step.get("path") or step.get("polyline")
                if isinstance(raw, str):
                    candidates.append(raw)
    if distance_m <= 0:
        for container in containers:
            for path_item in container.get("paths") or []:
                for step in path_item.get("steps") or []:
                    try:
                        distance_m += float(step.get("distance") or 0)
                        duration_s += float(step.get("duration") or 0)
                    except (TypeError, ValueError):
                        pass
    points: list[list[float]] = []
    for raw in candidates:
        for token in raw.split(";"):
            parts = token.split(",")
            if len(parts) < 2:
                continue
            try:
                lng, lat = float(parts[0]), float(parts[1])
            except ValueError:
                continue
            # 只接受合理的 GCJ-02 范围，防御性过滤脏数据
            if 70 <= lng <= 140 and 5 <= lat <= 55:
                points.append([lng, lat])
    if len(points) < 2:
        return None
    # 去重相邻重复点
    deduped = [points[0]]
    for point in points[1:]:
        if point != deduped[-1]:
            deduped.append(point)
    if len(deduped) < 2:
        return None
    return deduped, distance_m, duration_s


def _parse_traffic_factor(payload: dict) -> Optional[float]:
    """v3 交通态势 evaluation → 加法耗时系数；无法解析返回 None。

    evaluation 字段可能为百分比字符串（"9.35%"）或数值计数，
    统一折算为占比后计算：factor = 1 + 缓行占比×0.4 + 严重拥堵占比×1.4。
    """
    info = payload.get("trafficinfo") or {}
    evaluation = info.get("evaluation") or {}

    def fraction(field: str) -> float:
        raw = evaluation.get(field)
        if raw is None:
            return 0.0
        if isinstance(raw, list):
            raw = raw[0] if raw else None
        if isinstance(raw, str):
            raw = raw.strip().rstrip("%")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return 0.0
        # 百分比字符串 → 占比；数值计数按总量归一（无总量时视为已归一）
        return value / 100.0 if value > 1.5 else value

    expedite = fraction("expedite")
    congested = fraction("congested")
    blocked = fraction("blocked")
    unknown = fraction("unknown")
    total = expedite + congested + blocked + unknown
    if total <= 0:
        return None
    # 归一化（evaluation 占比合计应为 1，防御性归一）
    congested_frac = congested / total
    blocked_frac = blocked / total
    factor = 1.0 + congested_frac * 0.4 + blocked_frac * 1.4
    return round(min(2.5, max(1.0, factor)), 3)


class AMapRouteService:
    """两段式真实路径规划：骑手 → 门店 → 送达点，带 TTL 缓存与直线降级。"""

    # 简易熔断（进程级，跨实例共享）：请求异常（404/网络不可达）的接口不再尝试
    _broken_urls: set[str] = set()
    # 进程级缓存（跨实例共享）：DispatchService 每请求新建实例，
    # 若缓存挂在实例上，TTL 会完全失效 → 每次订单事件都真实调 API，配额迅速耗尽
    _cache: dict[tuple[str, str], tuple[float, RoutePlanResult]] = {}
    _traffic: tuple[float, float, str] | None = None  # (factor, fetched_at, source)
    _traffic_bbox: str = ""

    def __init__(
        self,
        *,
        key: str | None = None,
        direction_url: str | None = None,
        cache_ttl_seconds: int = 1800,
        fetcher: Callable[[str], dict] | None = None,
    ) -> None:
        settings = get_settings()
        self._key = (key if key is not None else settings.amap_rest_key).strip()
        self._url = (direction_url or settings.amap_direction_url or DEFAULT_DIRECTION_URL).strip()
        self._ttl = max(0, int(cache_ttl_seconds))
        self._fetcher = fetcher or self._http_get_json

    @property
    def enabled(self) -> bool:
        return bool(self._key)

    # ------------------------------------------------------------------
    # 公共接口
    # ------------------------------------------------------------------

    def plan_leg(self, origin: LngLat, destination: LngLat) -> RoutePlanResult:
        """规划一段骑行路径；失败降级为直线。结果缓存按起终点键控。"""
        cache_key = (
            f"{origin[0]:.6f},{origin[1]:.6f}",
            f"{destination[0]:.6f},{destination[1]:.6f}",
        )
        if self._ttl > 0:
            cached = self._cache.get(cache_key)
            if cached and time.monotonic() - cached[0] < self._ttl:
                return cached[1]

        result = self._plan_uncached(origin, destination, cache_key)
        if self._ttl > 0:
            # 缓存上限防御：超过 512 条时整体清空（演示场景足够）
            if len(self._cache) > 512:
                self._cache.clear()
            self._cache[cache_key] = (time.monotonic(), result)
        return result

    def plan_two_legs(
        self,
        rider: LngLat,
        pickup: LngLat,
        dropoff: LngLat,
    ) -> tuple[RoutePlanResult, RoutePlanResult]:
        """骑手→门店、门店→送达点两段规划（门店共享时命中缓存）。"""
        return (
            self.plan_leg(rider, pickup),
            self.plan_leg(pickup, dropoff),
        )

    # ------------------------------------------------------------------
    # 实时路况系数
    # ------------------------------------------------------------------

    def traffic_factor(self, tiles: list[str] | None = None, *, ttl_seconds: int = 90) -> float:
        """拉取矩形瓦片实时交通态势，折算为耗时系数 ∈ [1.0, 2.5]。

        - 交通态势矩形对角线有限长（全域 ~13.7km 会 INVALID_PARAMS），调用方需传
          分片后的小矩形瓦片列表；各瓦片结果取平均。
        - 加法系数（畅通为 1 基线）：缓行占比 × 0.4 + 严重拥堵占比 × 1.4；
          解析兼容百分比字符串（"9.35%"）与数值计数。
        - 失败返回 1.0 并标记 source；结果缓存 ttl 秒。
        """
        now = time.monotonic()
        key = ",".join(tiles or [])
        if (
            self._traffic is not None
            and self._traffic_bbox == key
            and now - self._traffic[1] < ttl_seconds
        ):
            return self._traffic[0]
        factor, source = 1.0, "unavailable"
        if self.enabled:
            factors: list[float] = []
            partial = False
            for idx, rect in enumerate(tiles or []):
                if idx > 0:
                    time.sleep(0.4)  # 个人开发者交通态势 QPS=3，连发会被拒
                try:
                    url = f"{TRAFFIC_URL}?rectangle={rect}&key={self._key}&extensions=all"
                    payload = self._fetcher(url)
                except Exception as exc:
                    logger.warning("traffic fetch failed: %s — %s", rect, exc)
                    partial = True
                    continue
                tile_factor = _parse_traffic_factor(payload)
                if tile_factor is not None:
                    factors.append(tile_factor)
                else:
                    partial = True
            if factors:
                factor = round(sum(factors) / len(factors), 3)
                source = "amap_partial" if (partial or len(factors) < len(tiles or [])) else "amap"
            else:
                factor, source = 1.0, "request_failed"
        self._traffic = (factor, now, source)
        self._traffic_bbox = key
        return factor

    def last_traffic(self) -> tuple[float, str]:
        """最近一次路况查询结果（系数, 来源），供 agent_stats 透出。"""
        if self._traffic is None:
            return (1.0, "not_queried")
        return (self._traffic[0], self._traffic[2])


    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    def _plan_uncached(
        self,
        origin: LngLat,
        destination: LngLat,
        cache_key: tuple[str, str],
    ) -> RoutePlanResult:
        if not self.enabled:
            return self._straight(origin, destination, "no_key")
        straight_m = _haversine_m(origin, destination)

        def is_plausible(
            distance_m: float,
            ratio: float = DETOUR_RATIO_LIMIT,
            extra: float = DETOUR_EXTRA_LIMIT_M,
        ) -> bool:
            """路线合理性质检：距离相对直线的绕行系数不超过阈值。"""
            return distance_m <= max(straight_m * ratio, straight_m + extra)

        # 接口链：电动车优先 → 骑行兜底（去重，配置的 URL 若不在链首则插入；
        # 已被熔断拉黑的接口直接跳过——如个人账号未开通电动车资源时该端点 404）
        chain = [ELECTRICBIKE_URL]
        if self._url not in chain:
            chain.append(self._url)
        last_failure = "request_failed"
        candidates: list[RoutePlanResult] = []
        for url in chain:
            if url in self._broken_urls:
                continue
            result, reason = self._fetch_route(
                url,
                cache_key,
                api_name="electricbike" if "electricbike" in url else "bicycling",
            )
            if result is None:
                if reason:
                    last_failure = reason
                continue
            if is_plausible(result.distance_m):
                return result
            candidates.append(result)
            # 骑行路网病态绕行（城中村禁行迂回等）→ 用机动车路线做参考上界
            driving, _ = self._fetch_route(
                DRIVING_URL,
                cache_key,
                api_name="driving_ref",
                extra_params="&show_fields=cost",
            )
            if driving is not None:
                candidates.append(driving)
                if is_plausible(driving.distance_m):
                    return driving
            last_failure = "implausible_detour"
        # 机动车路网仍不合理 → 步行路网兜底：骑手推车穿巷（城中村/单行区场景），
        # 步行路网连通小区路与人行道，阈值放宽到 3 倍 / +2.5km
        walking, _ = self._fetch_route(WALKING_URL, cache_key, api_name="walking_ref")
        if walking is not None:
            candidates.append(walking)
            if is_plausible(walking.distance_m, ratio=3.0, extra=2500.0):
                return walking
        # 全部路网都不合理（真实路网约束，如跨滨河大道 barrier）：
        # 仍取最短的可用真实路线，保证「所有路线都是真实路网」，只有
        # 无 Key / 全部请求失败时才降级直线。
        if candidates:
            return min(candidates, key=lambda item: item.distance_m)
        return self._straight(origin, destination, last_failure)

    def _fetch_route(
        self,
        url: str,
        cache_key: tuple[str, str],
        *,
        api_name: str,
        extra_params: str = "",
        retries: int = 2,
    ) -> tuple[Optional[RoutePlanResult], Optional[str]]:
        """请求并解析一段路径。

        返回 (结果, 失败原因)：请求失败 → (None, None)；请求成功但解析失败 →
        (None, "parse_failed")；成功 → (RoutePlanResult, None)。
        """
        payload = None
        for attempt in range(retries):  # 重试一次，抵御偶发超时
            try:
                request_url = (
                    f"{url}?origin={cache_key[0]}"
                    f"&destination={cache_key[1]}&key={self._key}{extra_params}"
                )
                payload = self._fetcher(request_url)
                break
            except Exception as exc:
                logger.warning("route fetch failed (attempt %d/%d): %s — %s", attempt + 1, retries, url, exc)
                if attempt == retries - 1:
                    # 端点级故障（404 等 HTTPError）：熔断，本进程内不再尝试
                    self._broken_urls.add(url)
                if attempt < retries - 1:
                    time.sleep(0.3)
        if payload is None:
            return None, None
        # 兼容 v5（status=="1"）与 v4（errcode==0）两种成功标记
        status_ok = (
            str(payload.get("status", "")) == "1"
            or str(payload.get("errcode", "")) == "0"
        )
        parsed = _parse_amap_route(payload) if status_ok else None
        if parsed is None:
            return None, "parse_failed"
        path, distance_m, duration_s = parsed
        if distance_m <= 0:
            distance_m = self._polyline_distance_m(path)
        return (
            RoutePlanResult(
                path=path,
                distance_m=round(distance_m),
                duration_s=round(duration_s),
                source="amap",
                api=api_name,
            ),
            None,
        )

    @staticmethod
    def _polyline_distance_m(path: list[list[float]]) -> float:
        total = 0.0
        for index in range(1, len(path)):
            a, b = path[index - 1], path[index]
            total += _haversine_m((a[0], a[1]), (b[0], b[1]))
        return round(total)

    def estimate_two_leg_minutes(
        self,
        origin: LngLat,
        waypoint: LngLat,
        destination: LngLat,
        *,
        traffic_factor: float = 1.0,
    ) -> float:
        """真实路线不可用时的 ETA 估算兜底：Haversine × 道路系数 ÷ 骑手速度。

        与 RouteEvaluator 的速度模型同口径（GeneticConfig.speed_m_per_minute
        的默认 350 m/min），再乘实时路况系数。供派单写回在路线降级时
        仍能写入一个明确的 eta_at（自动流转的判定依据）。
        """
        base = (
            _haversine_m(origin, waypoint) + _haversine_m(waypoint, destination)
        ) * 1.35
        minutes = base / 350.0
        return round(minutes * max(1.0, traffic_factor), 1)

    @staticmethod
    def _straight(origin: LngLat, destination: LngLat, source: str) -> RoutePlanResult:
        """直线降级：两端点折线，保底流程可用。"""
        distance = _haversine_m(origin, destination) * 1.35
        return RoutePlanResult(
            path=[[origin[0], origin[1]], [destination[0], destination[1]]],
            distance_m=round(distance),
            duration_s=0.0,
            source=source,
        )

    @staticmethod
    def _http_get_json(url: str) -> dict:
        request = urllib.request.Request(url, headers={"User-Agent": "takeaway-dispatch/1.0"})
        with urllib.request.urlopen(request, timeout=8) as response:
            return json.loads(response.read().decode("utf-8"))
