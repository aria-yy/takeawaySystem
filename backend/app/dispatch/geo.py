"""距离抽象：调度侧唯一的距离入口。

设计要点（对应纲要「智能体依赖自包含」三⑥）：
- 适应度评估、规则调度等决策路径只依赖 ``DistanceProvider`` 抽象；
- 默认实现 ``HaversineDistanceProvider`` 为纯本地计算（Haversine × 道路系数），
  不发起任何 HTTP 调用——遗传算法每代要评估上千次路径，绝不能依赖外部 API；
- 高德等真实路径规划 API 属于前端展示层（画路线 polyline），不进入决策路径。
- 坐标统一使用 GCJ-02 经纬度 ``(lng, lat)``（高德 JS API 原生坐标系）。
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

# 地球平均半径（米）
EARTH_RADIUS_M = 6_371_008.8

LngLat = tuple[float, float]


class DistanceProvider(ABC):
    """两点间行驶距离（米）。坐标为 (lng, lat)。"""

    @abstractmethod
    def distance_m(self, a: LngLat, b: LngLat) -> float:
        """返回 a→b 的行驶距离（米），必须为非负数。"""


@dataclass(frozen=True)
class HaversineDistanceProvider(DistanceProvider):
    """Haversine 球面距离 × 道路系数（默认 1.35，模拟非直线行驶）。"""

    road_factor: float = 1.35

    def __post_init__(self) -> None:
        if self.road_factor <= 0:
            raise ValueError("road_factor must be > 0")

    def distance_m(self, a: LngLat, b: LngLat) -> float:
        return round(haversine_m(a, b) * self.road_factor)


def haversine_m(a: LngLat, b: LngLat) -> float:
    """两经纬度点间的球面距离（米）。"""
    lng1, lat1 = math.radians(a[0]), math.radians(a[1])
    lng2, lat2 = math.radians(b[0]), math.radians(b[1])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def route_distance_m(points: list[list[float]], provider: DistanceProvider) -> float:
    """折线总长（米）：相邻点两两用 provider 累加。"""
    total = 0.0
    for index in range(1, len(points)):
        total += provider.distance_m(
            (points[index - 1][0], points[index - 1][1]),
            (points[index][0], points[index][1]),
        )
    return total
