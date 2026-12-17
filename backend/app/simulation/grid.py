"""网格地图：与前端江湾区 SVG 1000×800 坐标系对齐。"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GridPoint:
    """网格上的一点（示意像素坐标）。"""

    x: float
    y: float

    def as_list(self) -> list[float]:
        return [float(self.x), float(self.y)]

    def as_tuple(self) -> tuple[float, float]:
        return (float(self.x), float(self.y))


class GridMap:
    """无真实路网时的仿真平面；距离用欧氏像素再换算示意公里。"""

    # 与 frontend/src/scenario.ts 中 atlas viewBox 一致
    DEFAULT_WIDTH = 1000.0
    DEFAULT_HEIGHT = 800.0
    # 与 OrderMapper / scenario.createOrder 一致：约 90 px ≈ 0.1 km 步进
    PX_PER_KM_STEP = 90.0

    def __init__(
        self,
        width: float = DEFAULT_WIDTH,
        height: float = DEFAULT_HEIGHT,
        *,
        margin: float = 40.0,
    ) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("网格宽高必须为正数")
        self.width = float(width)
        self.height = float(height)
        self.margin = max(0.0, float(margin))

    def clamp(self, x: float, y: float) -> GridPoint:
        lo_x = self.margin
        hi_x = max(self.margin, self.width - self.margin)
        lo_y = self.margin
        hi_y = max(self.margin, self.height - self.margin)
        return GridPoint(
            x=min(max(float(x), lo_x), hi_x),
            y=min(max(float(y), lo_y), hi_y),
        )

    def contains(self, x: float, y: float) -> bool:
        return 0.0 <= float(x) <= self.width and 0.0 <= float(y) <= self.height

    def random_point(self, rng: random.Random) -> GridPoint:
        lo_x = self.margin
        hi_x = max(self.margin, self.width - self.margin)
        lo_y = self.margin
        hi_y = max(self.margin, self.height - self.margin)
        return GridPoint(x=rng.uniform(lo_x, hi_x), y=rng.uniform(lo_y, hi_y))

    @staticmethod
    def euclidean(a: GridPoint | tuple[float, float], b: GridPoint | tuple[float, float]) -> float:
        ax, ay = (a.x, a.y) if isinstance(a, GridPoint) else (a[0], a[1])
        bx, by = (b.x, b.y) if isinstance(b, GridPoint) else (b[0], b[1])
        return math.hypot(float(bx) - float(ax), float(by) - float(ay))

    def distance_km(
        self,
        a: GridPoint | tuple[float, float],
        b: GridPoint | tuple[float, float],
    ) -> float:
        px = self.euclidean(a, b)
        return round(px / self.PX_PER_KM_STEP) / 10

    def straight_route(
        self,
        pickup: GridPoint | tuple[float, float],
        dropoff: GridPoint | tuple[float, float],
    ) -> list[list[float]]:
        p = pickup if isinstance(pickup, GridPoint) else GridPoint(pickup[0], pickup[1])
        d = dropoff if isinstance(dropoff, GridPoint) else GridPoint(dropoff[0], dropoff[1])
        return [p.as_list(), d.as_list()]

    def to_dict(self) -> dict[str, float | int]:
        return {
            "width": self.width,
            "height": self.height,
            "margin": self.margin,
            "px_per_km_step": self.PX_PER_KM_STEP,
        }
