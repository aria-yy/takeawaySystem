"""地理框架：深圳福田真实经纬度（GCJ-02）下的仿真范围与随机点。"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GeoPoint:
    """GCJ-02 经纬度点：(lng, lat)。"""

    lng: float
    lat: float

    def as_list(self) -> list[float]:
        return [float(self.lng), float(self.lat)]

    def as_tuple(self) -> tuple[float, float]:
        return (float(self.lng), float(self.lat))


@dataclass(frozen=True)
class GeoFrame:
    """经纬度包围盒：仿真点生成与钳制范围。"""

    min_lng: float
    max_lng: float
    min_lat: float
    max_lat: float

    def __post_init__(self) -> None:
        if self.min_lng >= self.max_lng or self.min_lat >= self.max_lat:
            raise ValueError("GeoFrame 包围盒无效：min 必须小于 max")

    def clamp(self, lng: float, lat: float) -> GeoPoint:
        return GeoPoint(
            lng=min(max(float(lng), self.min_lng), self.max_lng),
            lat=min(max(float(lat), self.min_lat), self.max_lat),
        )

    def contains(self, lng: float, lat: float) -> bool:
        return self.min_lng <= float(lng) <= self.max_lng and self.min_lat <= float(lat) <= self.max_lat

    def random_point(self, rng: random.Random) -> GeoPoint:
        return GeoPoint(
            lng=rng.uniform(self.min_lng, self.max_lng),
            lat=rng.uniform(self.min_lat, self.max_lat),
        )

    def straight_route(self, pickup: GeoPoint, dropoff: GeoPoint) -> list[list[float]]:
        """两经纬度点间的直连折线（展示用；决策距离一律走 DistanceProvider）。"""
        return [pickup.as_list(), dropoff.as_list()]

    def center(self) -> GeoPoint:
        return GeoPoint(
            lng=(self.min_lng + self.max_lng) / 2,
            lat=(self.min_lat + self.max_lat) / 2,
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "min_lng": self.min_lng,
            "max_lng": self.max_lng,
            "min_lat": self.min_lat,
            "max_lat": self.max_lat,
        }


# 深圳仿真区域：华强北—福田CBD—上下沙（GCJ-02）
FUTIAN_FRAME = GeoFrame(
    min_lng=114.015,
    max_lng=114.125,
    min_lat=22.505,
    max_lat=22.565,
)

# 全局缺省点：福田中心附近（替代旧网格缺省 500,400）
SZ_CENTER: tuple[float, float] = (114.070, 22.535)
