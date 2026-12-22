"""可复现订单生成器。"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from app.models.enums import OrderStatus
from app.simulation.catalog import CatalogPlace, SimulationCatalog
from app.simulation.geo import FUTIAN_FRAME, GeoFrame, GeoPoint


@dataclass(frozen=True, slots=True)
class GeneratedOrderSpec:
    """尚未落库的订单规格（由 SimulationService 写入）。"""

    order_no: str
    merchant_index: int
    items_summary: str
    dropoff_address: str
    dropoff: GeoPoint
    required_delivery_at: datetime
    status: OrderStatus
    estimated_prep_minutes: int | None
    progress: float
    route_points: list[list[float]]


class OrderGenerator:
    """用固定 seed 的 Random 生成订单规格，保证同 seed 可复现。"""

    # 固定演示锚点（UTC 04:00 ≈ 北京时间 12:00）。不可用 datetime.now()，
    # 否则同 seed 跨日 required_delivery_at 会漂移，破坏对比实验可复现性。
    DEMO_BASE_UTC = datetime(2026, 6, 1, 4, 0, 0, tzinfo=timezone.utc)

    def __init__(
        self,
        frame: GeoFrame | None = None,
        catalog: SimulationCatalog | None = None,
    ) -> None:
        self._frame = frame or FUTIAN_FRAME
        self._catalog = catalog or SimulationCatalog()

    def generate(
        self,
        *,
        seed: int,
        count: int,
        merchant_points: Sequence[tuple[float, float]],
        merchant_names: Sequence[str] | None = None,
        base_time: datetime | None = None,
        order_no_prefix: str = "SIM",
        status_weights: dict[OrderStatus, float] | None = None,
    ) -> list[GeneratedOrderSpec]:
        if count < 0:
            raise ValueError("订单数量不能为负")
        if count == 0:
            return []
        if not merchant_points:
            raise ValueError("至少需要一个商家坐标才能生成订单")

        rng = random.Random(int(seed))
        anchor = base_time or self.DEMO_BASE_UTC
        # 对齐演示种子：约北京时间 12:00 的 UTC 锚点；日期来自 anchor（默认固定）
        base = anchor.astimezone(timezone.utc).replace(
            hour=4, minute=0, second=0, microsecond=0
        )
        weights = status_weights or {
            OrderStatus.PENDING_ACCEPT: 0.25,
            OrderStatus.PENDING_DISPATCH: 0.35,
            OrderStatus.PICKED_UP: 0.40,
        }
        statuses = list(weights.keys())
        status_w = [float(weights[s]) for s in statuses]

        specs: list[GeneratedOrderSpec] = []
        for index in range(count):
            merchant_index = rng.randrange(len(merchant_points))
            mx, my = merchant_points[merchant_index]
            merchant_point = (float(mx), float(my))
            pickup = GeoPoint(float(mx), float(my))
            drop = self._pick_dropoff(rng, merchant_point)
            item = rng.choice(self._catalog.menu_items)
            due_minutes = rng.randint(35, 90)
            status = rng.choices(statuses, weights=status_w, k=1)[0]
            prep: int | None = None
            progress = 0.0
            if status == OrderStatus.PENDING_DISPATCH:
                prep = rng.randint(8, 25)
            elif status == OrderStatus.PICKED_UP:
                prep = rng.randint(8, 25)
                progress = round(rng.uniform(0.05, 0.55), 2)

            order_no = f"{order_no_prefix}-{seed:04d}-{index + 1:04d}"
            if merchant_names and 0 <= merchant_index < len(merchant_names):
                # 名称仅影响可读性；规格本身不强制带商家名
                _ = merchant_names[merchant_index]

            specs.append(
                GeneratedOrderSpec(
                    order_no=order_no,
                    merchant_index=merchant_index,
                    items_summary=item,
                    dropoff_address=drop.name,
                    dropoff=drop.point,
                    required_delivery_at=base + timedelta(minutes=due_minutes),
                    status=status,
                    estimated_prep_minutes=prep,
                    progress=progress,
                    route_points=self._frame.straight_route(pickup, drop.point),
                )
            )
        return specs

    def _pick_dropoff(
        self,
        rng: random.Random,
        merchant_point: tuple[float, float],
        *,
        budget_km: float = 2.0,
    ) -> CatalogPlace:
        """就近挑选送达点（美团式分布：绝大多数订单在 3km 路程圈内）。

        - 75% 从目录送达点里选「路程估计 ≤ budget_km」的最近候选之一；
        - 25% 生成随机的「XX 村/小区」送达点，也限制在商家 budget_km 圈内
          （替代旧的全图随机撒点——那会产生跨区超长单）。
        - 边境护栏：lat < 22.516 属皇岗口岸管制区边缘，骑行路网会绕出
          6~14km 的巨环，随机点一律不允许落入。
        - 距离用 Haversine × 道路系数估算；无候选时取最近的一个。
        """
        from app.dispatch.geo import HaversineDistanceProvider

        provider = HaversineDistanceProvider()
        border_min_lat = 22.516

        def est(point: GeoPoint) -> float:
            if point.lat < border_min_lat:
                return float("inf")  # 边境带直接判为不可用
            return provider.distance_m(merchant_point, point.as_tuple()) / 1000.0

        in_budget = [place for place in self._catalog.dropoffs if est(place.point) <= budget_km]
        if rng.random() < 0.75 and in_budget:
            in_budget.sort(key=lambda place: est(place.point))
            return rng.choice(in_budget[: max(1, len(in_budget) // 2 + 1)])
        # 随机送达点：商家附近 budget_km 圈内（经纬度近似偏移：
        # 0.012° lng ≈ 1.2km、0.010° lat ≈ 1.1km，随 budget 缩放）
        for _ in range(8):
            lng_off = rng.uniform(-0.012, 0.012) * (budget_km / 2.4)
            lat_off = rng.uniform(-0.010, 0.010) * (budget_km / 2.4)
            point = self._frame.clamp(merchant_point[0] + lng_off, merchant_point[1] + lat_off)
            if est(point) <= budget_km:
                name = rng.choice(self._catalog.extra_dropoff_names)
                return CatalogPlace(name=name, point=point)
        # 兜底：目录里最近的一个
        nearest = min(self._catalog.dropoffs, key=lambda place: est(place.point))
        return nearest
