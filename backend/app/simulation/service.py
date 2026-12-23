"""仿真编排：种子场景、放置实体、生成并落库订单。"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider
from app.services.order_mapper import OrderMapper
from app.simulation.catalog import SimulationCatalog
from app.simulation.generator import OrderGenerator
from app.simulation.geo import FUTIAN_FRAME, GeoFrame, GeoPoint


@dataclass(slots=True)
class SimulationSnapshot:
    seed: int | None
    map: dict[str, float | int]
    merchant_count: int
    rider_count: int
    order_count: int
    pending_accept: int
    pending_dispatch: int
    delivering: int


@dataclass(slots=True)
class SeedResult:
    seed: int
    merchants: list[Merchant]
    riders: list[Rider]
    orders: list[Order]
    cleared: bool


@dataclass(slots=True)
class PlaceResult:
    merchants: list[Merchant]
    riders: list[Rider]


@dataclass(slots=True)
class GenerateOrdersResult:
    seed: int
    orders: list[Order]


class SimulationService:
    """网格仿真门面：可复现 seed，供调度与演示实验使用。"""

    def __init__(
        self,
        session: Session,
        *,
        frame: GeoFrame | None = None,
        catalog: SimulationCatalog | None = None,
        generator: OrderGenerator | None = None,
    ) -> None:
        self._session = session
        self._frame = frame or FUTIAN_FRAME
        self._catalog = catalog or SimulationCatalog()
        self._generator = generator or OrderGenerator(self._frame, self._catalog)
        self._last_seed: int | None = None

    @property
    def frame(self) -> GeoFrame:
        return self._frame

    def get_map(self) -> dict[str, float | int]:
        return self._frame.to_dict()

    def status(self, seed: int | None = None) -> SimulationSnapshot:
        effective_seed = seed if seed is not None else self._last_seed
        merchant_count = self._session.scalar(select(func.count()).select_from(Merchant)) or 0
        rider_count = self._session.scalar(select(func.count()).select_from(Rider)) or 0
        order_count = self._session.scalar(select(func.count()).select_from(Order)) or 0
        pending_accept = self._count_orders(OrderStatus.PENDING_ACCEPT)
        pending_dispatch = self._count_orders(OrderStatus.PENDING_DISPATCH)
        delivering = self._count_orders_multi(OrderStatus.DELIVERING, OrderStatus.PICKED_UP)
        return SimulationSnapshot(
            seed=effective_seed,
            map=self.get_map(),
            merchant_count=int(merchant_count),
            rider_count=int(rider_count),
            order_count=int(order_count),
            pending_accept=pending_accept,
            pending_dispatch=pending_dispatch,
            delivering=delivering,
        )

    def seed_scenario(
        self,
        *,
        seed: int,
        merchant_count: int = 6,
        rider_count: int = 5,
        order_count: int = 0,
        clear_existing: bool = True,
        use_catalog_anchors: bool = True,
    ) -> SeedResult:
        if merchant_count < 1:
            raise ValueError("商家数量至少为 1")
        if rider_count < 1:
            raise ValueError("骑手数量至少为 1")
        if order_count < 0:
            raise ValueError("订单数量不能为负")

        cleared = False
        if clear_existing:
            self._clear_all()
            cleared = True

        rng = random.Random(int(seed))
        merchants = self._build_merchants(
            rng,
            merchant_count,
            use_catalog_anchors=use_catalog_anchors,
        )
        riders = self._build_riders(
            rng,
            rider_count,
            use_catalog_anchors=use_catalog_anchors,
        )
        self._session.add_all(merchants)
        self._session.add_all(riders)
        self._session.flush()

        orders: list[Order] = []
        if order_count > 0:
            orders = self._persist_generated(
                seed=seed,
                count=order_count,
                merchants=merchants,
                order_no_prefix="SEED",
                riders=riders,
            )

        self._session.commit()
        self._last_seed = int(seed)
        return SeedResult(
            seed=int(seed),
            merchants=merchants,
            riders=riders,
            orders=self._reload_orders([o.id for o in orders]),
            cleared=cleared,
        )

    def generate_orders(
        self,
        *,
        seed: int,
        count: int = 8,
        merchant_ids: list[int] | None = None,
        clear_orders: bool = False,
    ) -> GenerateOrdersResult:
        if count < 0:
            raise ValueError("订单数量不能为负")

        if clear_orders:
            self._session.execute(delete(Order))
            self._session.flush()
            # 清单后骑手状态对账：0 单在手的"配送中"骑手回置空闲
            from app.services.rider_service import RiderService

            RiderService(self._session).reconcile_statuses()
            self._session.flush()

        merchants = self._resolve_merchants(merchant_ids)
        if not merchants:
            raise ValueError("没有可用商家，请先 seed 或放置商家")

        riders = list(self._session.scalars(select(Rider)).all())
        orders = self._persist_generated(
            seed=seed,
            count=count,
            merchants=merchants,
            order_no_prefix="SIM",
            riders=riders,
        )
        self._session.commit()
        self._last_seed = int(seed)
        return GenerateOrdersResult(
            seed=int(seed),
            orders=self._reload_orders([o.id for o in orders]),
        )

    def place_entities(
        self,
        *,
        seed: int | None = None,
        merchants: list[dict] | None = None,
        riders: list[dict] | None = None,
        replace: bool = False,
    ) -> PlaceResult:
        """在网格上放置/更新商家与骑手。

        - 提供 id 则更新坐标（及可选名称/状态）
        - 无 id 则新建
        - replace=True 时先清空对应实体（会级联清订单若清商家）
        """
        rng = random.Random(int(seed)) if seed is not None else None

        if replace:
            if merchants is not None:
                self._session.execute(delete(Order))
                self._session.execute(delete(Merchant))
            if riders is not None:
                # 仅解绑骑手，保留订单
                for rider in self._session.scalars(select(Rider)).all():
                    for order in list(rider.orders):
                        order.rider_id = None
                self._session.execute(delete(Rider))
            self._session.flush()

        placed_merchants: list[Merchant] = []
        if merchants is not None:
            for index, item in enumerate(merchants):
                placed_merchants.append(self._place_one_merchant(item, index, rng))

        placed_riders: list[Rider] = []
        if riders is not None:
            for index, item in enumerate(riders):
                placed_riders.append(self._place_one_rider(item, index, rng))

        self._session.commit()
        if seed is not None:
            self._last_seed = int(seed)

        if not placed_merchants and merchants is None:
            placed_merchants = list(
                self._session.scalars(select(Merchant).order_by(Merchant.id)).all()
            )
        if not placed_riders and riders is None:
            placed_riders = list(
                self._session.scalars(select(Rider).order_by(Rider.id)).all()
            )
        return PlaceResult(merchants=placed_merchants, riders=placed_riders)

    def orders_as_read(self, orders: list[Order]):
        return [OrderMapper.to_read(order) for order in orders]

    def _count_orders(self, status: OrderStatus) -> int:
        value = self._session.scalar(
            select(func.count()).select_from(Order).where(Order.status == status)
        )
        return int(value or 0)

    def _count_orders_multi(self, *statuses: OrderStatus) -> int:
        value = self._session.scalar(
            select(func.count()).select_from(Order).where(Order.status.in_(statuses))
        )
        return int(value or 0)

    def _clear_all(self) -> None:
        self._session.execute(delete(Order))
        self._session.execute(delete(Rider))
        self._session.execute(delete(Merchant))
        self._session.flush()

    def _build_merchants(
        self,
        rng: random.Random,
        count: int,
        *,
        use_catalog_anchors: bool,
    ) -> list[Merchant]:
        merchants: list[Merchant] = []
        catalog = list(self._catalog.merchants)
        extras = list(self._catalog.extra_merchant_names)
        for index in range(count):
            if use_catalog_anchors and index < len(catalog):
                place = catalog[index]
                merchants.append(
                    Merchant(
                        name=place.name,
                        address=place.address or place.name,
                        lng=place.point.lng,
                        lat=place.point.lat,
                    )
                )
                continue
            name = extras[(index - len(catalog)) % len(extras)] if extras else f"仿真商家-{index + 1}"
            if index >= len(catalog):
                name = f"{name}#{index + 1}"
            point = self._frame.random_point(rng)
            merchants.append(
                Merchant(
                    name=name,
                    address=f"福田坐标 ({point.lng:.5f},{point.lat:.5f})",
                    lng=point.lng,
                    lat=point.lat,
                )
            )
        return merchants

    def _build_riders(
        self,
        rng: random.Random,
        count: int,
        *,
        use_catalog_anchors: bool,
    ) -> list[Rider]:
        riders: list[Rider] = []
        catalog = list(self._catalog.riders)
        extras = list(self._catalog.extra_rider_names)
        for index in range(count):
            if use_catalog_anchors and index < len(catalog):
                entry = catalog[index]
                riders.append(
                    Rider(
                        name=entry.name,
                        status=RiderStatus.IDLE,
                        lng=entry.point.lng,
                        lat=entry.point.lat,
                    )
                )
                continue
            name = extras[(index - len(catalog)) % len(extras)] if extras else f"仿真骑手-{index + 1}"
            if index >= len(catalog):
                name = f"{name}#{index + 1}"
            point = self._frame.random_point(rng)
            riders.append(
                Rider(
                    name=name,
                    status=RiderStatus.IDLE,
                    lng=point.lng,
                    lat=point.lat,
                )
            )
        return riders

    def _resolve_merchants(self, merchant_ids: list[int] | None) -> list[Merchant]:
        if merchant_ids:
            rows = list(
                self._session.scalars(
                    select(Merchant).where(Merchant.id.in_(merchant_ids)).order_by(Merchant.id)
                ).all()
            )
            found = {m.id for m in rows}
            missing = [mid for mid in merchant_ids if mid not in found]
            if missing:
                raise ValueError(f"商家不存在: {missing}")
            return rows
        return list(self._session.scalars(select(Merchant).order_by(Merchant.id)).all())

    def _persist_generated(
        self,
        *,
        seed: int,
        count: int,
        merchants: list[Merchant],
        order_no_prefix: str,
        riders: list[Rider] | None = None,
    ) -> list[Order]:
        points = [
            (float(m.lng or 0.0), float(m.lat or 0.0)) for m in merchants
        ]
        names = [m.name for m in merchants]
        specs = self._generator.generate(
            seed=seed,
            count=count,
            merchant_points=points,
            merchant_names=names,
            order_no_prefix=order_no_prefix,
        )
        # 配送中/已取餐的订单必须有骑手（真实平台语义）：就近指派现有骑手
        # （负载优先 + 距离最近，避免远端骑手组合出超长路线），
        # 并把骑手置为配送中，否则会出现"配送中却没有骑手"的演示脏数据。
        from app.dispatch.geo import HaversineDistanceProvider

        provider = HaversineDistanceProvider()
        busy_riders = [rider for rider in (riders or []) if rider.lng is not None]
        loads: dict[int, int] = {}

        def pick_rider(index: int, merchant_pt: tuple[float, float]) -> Rider | None:
            if not busy_riders:
                return None
            return min(
                busy_riders,
                key=lambda rider: (
                    loads.get(rider.id, 0),
                    provider.distance_m(
                        (float(rider.lng), float(rider.lat)), merchant_pt
                    ),
                    rider.id,
                ),
            )
        # 避免与已有 order_no 冲突：同 seed 重复生成时追加时间戳后缀
        existing = set(self._session.scalars(select(Order.order_no)).all())
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        # 把生成器的固定锚点（DEMO_BASE_UTC）平移到「当前时刻」（截断到分钟）：
        # 相对时限（due − 锚点）仍由 seed 唯一决定、可复现，但绝对时间不再落在过去，
        # 避免演示/实验时全部订单天然超时（超时率 100% bug）。
        now_base = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        anchor = OrderGenerator.DEMO_BASE_UTC
        orders: list[Order] = []
        spec_index = 0
        for spec in specs:
            order_no = spec.order_no
            if order_no in existing:
                order_no = f"{order_no}-{stamp}"
            due_shifted = now_base + (
                spec.required_delivery_at - anchor
            )
            merchant = merchants[spec.merchant_index]
            rider = (
                pick_rider(spec_index, (float(merchant.lng), float(merchant.lat)))
                if spec.status in (OrderStatus.DELIVERING, OrderStatus.PICKED_UP)
                else None
            )
            if rider is not None:
                rider.status = RiderStatus.DELIVERING
                loads[rider.id] = loads.get(rider.id, 0) + 1
            order = Order(
                order_no=order_no,
                status=spec.status,
                merchant_id=merchant.id,
                rider_id=rider.id if rider is not None else None,
                items_summary=spec.items_summary,
                pickup_address=merchant.name,
                dropoff_address=spec.dropoff_address,
                required_delivery_at=due_shifted,
                estimated_prep_minutes=spec.estimated_prep_minutes,
                pickup_lng=merchant.lng,
                pickup_lat=merchant.lat,
                dropoff_lng=spec.dropoff.lng,
                dropoff_lat=spec.dropoff.lat,
                route_points=spec.route_points,
                progress=spec.progress,
            )
            existing.add(order_no)
            self._session.add(order)
            orders.append(order)
        self._session.flush()
        return orders

    def _reload_orders(self, order_ids: list[int]) -> list[Order]:
        if not order_ids:
            return []
        rows = list(
            self._session.scalars(
                select(Order)
                .options(joinedload(Order.merchant), joinedload(Order.rider))
                .where(Order.id.in_(order_ids))
                .order_by(Order.id)
            )
            .unique()
            .all()
        )
        return rows

    def _place_one_merchant(
        self,
        item: dict,
        index: int,
        rng: random.Random | None,
    ) -> Merchant:
        merchant_id = item.get("id")
        name = item.get("name")
        address = item.get("address")
        x = item.get("lng")
        y = item.get("lat")

        if x is None or y is None:
            if rng is None:
                raise ValueError(f"商家[{index}] 缺少 lng/lat，且未提供 seed")
            point = self._frame.random_point(rng)
            x, y = point.lng, point.lat
        else:
            clamped = self._frame.clamp(float(x), float(y))
            x, y = clamped.lng, clamped.lat

        if merchant_id is not None:
            merchant = self._session.get(Merchant, int(merchant_id))
            if merchant is None:
                raise ValueError(f"商家不存在: {merchant_id}")
            merchant.lng = float(x)
            merchant.lat = float(y)
            if name:
                merchant.name = str(name)
            if address is not None:
                merchant.address = str(address)
            return merchant

        merchant = Merchant(
            name=str(name or f"仿真商家-{index + 1}"),
            address=str(address or ""),
            lng=float(x),
            lat=float(y),
        )
        self._session.add(merchant)
        self._session.flush()
        return merchant

    def _place_one_rider(
        self,
        item: dict,
        index: int,
        rng: random.Random | None,
    ) -> Rider:
        rider_id = item.get("id")
        name = item.get("name")
        status_raw = item.get("status")
        x = item.get("lng")
        y = item.get("lat")

        if x is None or y is None:
            if rng is None:
                raise ValueError(f"骑手[{index}] 缺少 lng/lat，且未提供 seed")
            point = self._frame.random_point(rng)
            x, y = point.lng, point.lat
        else:
            clamped = self._frame.clamp(float(x), float(y))
            x, y = clamped.lng, clamped.lat

        status = RiderStatus.IDLE
        if status_raw is not None:
            status = RiderStatus(status_raw) if not isinstance(status_raw, RiderStatus) else status_raw

        if rider_id is not None:
            rider = self._session.get(Rider, int(rider_id))
            if rider is None:
                raise ValueError(f"骑手不存在: {rider_id}")
            rider.lng = float(x)
            rider.lat = float(y)
            if name:
                rider.name = str(name)
            if status_raw is not None:
                rider.status = status
            return rider

        rider = Rider(
            name=str(name or f"仿真骑手-{index + 1}"),
            status=status,
            lng=float(x),
            lat=float(y),
        )
        self._session.add(rider)
        self._session.flush()
        return rider
