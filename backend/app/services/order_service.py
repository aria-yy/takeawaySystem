"""订单服务：生命周期、待派池、执行跟踪；接单可触发重规划。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import AppSettings, get_settings
from app.models.enums import OrderStatus, RiderStatus
from app.models.order import Order
from app.models.rider import Rider
from app.dispatch.geo import HaversineDistanceProvider
from app.schemas.order import OrderCreate, OrderUpdate
from app.services.dispatch_service import DispatchResult, DispatchService
from app.services.order_mapper import OrderMapper


class DuplicateOrderNoError(ValueError):
    """订单号已存在。"""


class OrderService:
    def __init__(
        self,
        session: Session,
        settings: AppSettings | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()

    def list_orders(
        self,
        status: OrderStatus | None = None,
        merchant_id: int | None = None,
    ) -> list[Order]:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .order_by(Order.id.desc())
        )
        if status is not None:
            stmt = stmt.where(Order.status == status)
        if merchant_id is not None:
            stmt = stmt.where(Order.merchant_id == merchant_id)
        return list(self._session.scalars(stmt).unique().all())

    def pending_pool(self) -> list[Order]:
        """待派订单池（感知输入）。"""
        return self.list_orders(status=OrderStatus.PENDING_DISPATCH)

    def get_order(self, order_id: int) -> Order | None:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .where(Order.id == order_id)
        )
        return self._session.scalars(stmt).unique().first()

    @staticmethod
    def _validate_coord(lng: Optional[float], lat: Optional[float], label: str) -> None:
        """GCJ-02 范围防线：拒绝网格像素等非法坐标混入（否则路线规划/距离全部失真）。"""
        if lng is None or lat is None:
            return
        if not (70 <= lng <= 140 and 5 <= lat <= 55):
            raise ValueError(f"{label}坐标非法（应为 GCJ-02 经纬度）：({lng}, {lat})")

    def create_order(self, payload: OrderCreate) -> Order:
        order_no = payload.order_no or self._next_order_no()
        pickup = payload.pickup_address
        pickup_lng = payload.pickup_lng
        pickup_lat = payload.pickup_lat
        self._validate_coord(payload.dropoff_lng, payload.dropoff_lat, "送达点")
        self._validate_coord(pickup_lng, pickup_lat, "取餐点")
        if payload.merchant_id is not None:
            from app.models.merchant import Merchant

            merchant = self._session.get(Merchant, payload.merchant_id)
            if merchant is not None:
                if not pickup:
                    pickup = merchant.name
                if pickup_lng is None:
                    pickup_lng = merchant.lng
                if pickup_lat is None:
                    pickup_lat = merchant.lat
        route = payload.route_points
        if route is None and (
            pickup_lng is not None
            and pickup_lat is not None
            and payload.dropoff_lng is not None
            and payload.dropoff_lat is not None
        ):
            route = [
                [float(pickup_lng), float(pickup_lat)],
                [float(payload.dropoff_lng), float(payload.dropoff_lat)],
            ]
        # 时区归一化：SQLite 落库会丢掉 tzinfo 只存墙上时钟，带时区的入参
        # （如 +08:00）必须先转成 UTC，否则读回后被当作 UTC、时限凭空 +8 小时，
        # urgent 分支永不触发、超时判定错位。
        required_at = payload.required_delivery_at
        if required_at is not None and required_at.tzinfo is not None:
            required_at = required_at.astimezone(timezone.utc)
        order = Order(
            order_no=order_no,
            merchant_id=payload.merchant_id,
            items_summary=payload.items_summary,
            pickup_address=pickup,
            dropoff_address=payload.dropoff_address,
            required_delivery_at=required_at,
            pickup_lng=pickup_lng,
            pickup_lat=pickup_lat,
            dropoff_lng=payload.dropoff_lng,
            dropoff_lat=payload.dropoff_lat,
            route_points=route,
            progress=0.0,
            status=OrderStatus.PENDING_ACCEPT,
        )
        self._session.add(order)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            detail = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
            if "order_no" in detail or "UNIQUE" in detail.upper():
                raise DuplicateOrderNoError(
                    f"订单号已存在: {order_no}"
                ) from exc
            raise
        return self.get_order(order.id) or order

    def update_order(self, order_id: int, payload: OrderUpdate) -> Order | None:
        order = self.get_order(order_id)
        if order is None:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(order, key, value)
        self._session.commit()
        return self.get_order(order_id)

    def accept_order(
        self,
        order_id: int,
        prep_minutes: int | None = None,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        """商家接单：待接单 → 待派单；可选自动派单重规划。"""
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status != OrderStatus.PENDING_ACCEPT:
            raise ValueError("只有待接单可以接单")

        minutes = prep_minutes
        if minutes is None and order.merchant is not None:
            minutes = order.merchant.typical_prep_minutes
        if minutes is None:
            minutes = 15
        order.status = OrderStatus.PENDING_DISPATCH
        order.estimated_prep_minutes = minutes
        self._session.commit()
        refreshed = self.get_order(order_id)

        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        dispatch_result: Optional[DispatchResult] = None
        if should:
            dispatch_result = self._dispatch().replan(
                trigger="new_order",
                mode=self._settings.dispatch_default_mode,
            )
            # auto_dispatch 在同一 session 改写了 rider_id：expire 后重取，
            # 否则响应快照里 rider_name 还是接单前的旧值（None）
            self._session.expire(order)
            refreshed = self.get_order(order_id)
        return refreshed, dispatch_result

    def mark_picked_up(self, order_id: int) -> Order | None:
        """执行跟踪：取餐中订单标记已取餐（进入配送中）。"""
        order = self.get_order(order_id)
        if order is None:
            return None
        if order.status != OrderStatus.DELIVERING:
            raise ValueError("只有取餐中（已派单）订单可以标记取餐")
        order.status = OrderStatus.PICKED_UP
        order.progress = max(float(order.progress or 0.0), 0.45)
        self._session.commit()
        return self.get_order(order_id)

    def complete_order(
        self,
        order_id: int,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        """执行跟踪：送达完成；骑手无在手单时回空闲，并触发重规划。"""
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status not in {OrderStatus.DELIVERING, OrderStatus.PICKED_UP}:
            raise ValueError("只有取餐中/配送中订单可以完成送达")

        rider_id = order.rider_id
        order.status = OrderStatus.DELIVERED
        order.progress = 1.0
        order.eta_at = datetime.now(timezone.utc)
        self._session.commit()

        if rider_id is not None:
            self._release_rider_if_idle(rider_id)

        dispatch_result: Optional[DispatchResult] = None
        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        if should:
            dispatch_result = self._dispatch().replan(
                trigger="rider_state_change",
                mode=self._settings.dispatch_default_mode,
            )
        return self.get_order(order_id), dispatch_result

    def advance_auto_states(self) -> int:
        """仿真时钟：按骑手实时位置与 ETA 自动推进配送状态。

        - 取餐中（delivering）：骑手实时位置进入门店地理围栏（≤60 米）
          → 自动变为已取餐（picked_up）；ETA 已过作为兜底触发；
        - 已取餐（picked_up）：预计送达时刻（eta_at）已过
          → 自动变为已送达（delivered），骑手无在手单时回空闲。

        由应用 lifespan 的仿真时钟任务每 10 秒调用一次；返回推进的订单数。
        """
        now = datetime.now(timezone.utc)
        changed = 0
        provider = HaversineDistanceProvider()
        arrival_radius_m = 60.0

        from app.services.rider_service import RiderService

        rider_service = RiderService(self._session)

        delivering = list(
            self._session.scalars(
                select(Order).where(Order.status == OrderStatus.DELIVERING)
            ).all()
        )
        delivering_rider_ids = [o.rider_id for o in delivering if o.rider_id]
        delivering_riders = (
            list(
                self._session.scalars(
                    select(Rider).where(Rider.id.in_(delivering_rider_ids))
                ).all()
            )
            if delivering_rider_ids
            else []
        )
        positions = rider_service.live_positions(delivering_riders, now)
        for order in delivering:
            pickup_eta = order.pickup_eta_at
            if pickup_eta is None:
                # pickup_eta 缺失的存量单：以规定送达时间兜底（届时强制取餐并送达）
                pickup_eta = order.required_delivery_at
            if pickup_eta is None:
                continue
            if pickup_eta.tzinfo is None:
                pickup_eta = pickup_eta.replace(tzinfo=timezone.utc)
            eta_passed = pickup_eta <= now
            # 地理围栏判定：骑手实时位置距门店 ≤60 米即到店取餐；
            # ETA 已过作为兜底（位置数据不足时保证链路仍会推进）
            position = positions.get(order.rider_id or 0)
            geo_arrived = False
            if (
                position is not None
                and order.pickup_lng is not None
                and order.pickup_lat is not None
            ):
                dist = provider.distance_m(
                    position, (order.pickup_lng, order.pickup_lat)
                )
                geo_arrived = dist <= arrival_radius_m
            if geo_arrived or eta_passed:
                order.status = OrderStatus.PICKED_UP
                order.progress = max(float(order.progress or 0.0), 0.45)
                changed += 1

        picked_up = list(
            self._session.scalars(
                select(Order).where(Order.status == OrderStatus.PICKED_UP)
            ).all()
        )
        released_riders: set[int] = set()
        for order in picked_up:
            eta = order.eta_at
            if eta is None:
                # eta 缺失的存量单：以规定送达时间（承诺时限）作为自动送达的
                # 兜底判定依据，并回写 eta_at 使展示与判定使用同一字段
                eta = order.required_delivery_at
            if eta is None:
                continue
            if eta.tzinfo is None:
                eta = eta.replace(tzinfo=timezone.utc)
            if eta <= now:
                order.status = OrderStatus.DELIVERED
                order.progress = 1.0
                order.eta_at = now
                changed += 1
                if order.rider_id is not None:
                    released_riders.add(order.rider_id)

        if changed:
            self._session.commit()
        for rider_id in released_riders:
            self._release_rider_if_idle(rider_id)
        if released_riders:
            self._session.commit()
        return changed

    def cancel_order(
        self,
        order_id: int,
        *,
        auto_dispatch: bool | None = None,
    ) -> tuple[Order | None, Optional[DispatchResult]]:
        order = self.get_order(order_id)
        if order is None:
            return None, None
        if order.status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}:
            raise ValueError("已完成或已取消的订单不能再取消")

        rider_id = order.rider_id
        was_delivering = order.status in {OrderStatus.DELIVERING, OrderStatus.PICKED_UP}
        order.status = OrderStatus.CANCELLED
        self._session.commit()

        rider_freed = False
        if was_delivering and rider_id is not None:
            rider_freed = self._release_rider_if_idle(rider_id)

        dispatch_result: Optional[DispatchResult] = None
        should = (
            self._settings.auto_dispatch if auto_dispatch is None else auto_dispatch
        )
        if should and rider_freed:
            dispatch_result = self._dispatch().replan(
                trigger="rider_state_change",
                mode=self._settings.dispatch_default_mode,
            )
        return self.get_order(order_id), dispatch_result

    def _release_rider_if_idle(self, rider_id: int) -> bool:
        """If the rider has no remaining delivering orders, mark idle. Returns True if freed."""
        remaining = self._session.scalar(
            select(Order.id)
            .where(
                Order.rider_id == rider_id,
                Order.status.in_(
                    [OrderStatus.DELIVERING, OrderStatus.PICKED_UP]
                ),
            )
            .limit(1)
        )
        if remaining is not None:
            return False
        rider = self._session.get(Rider, rider_id)
        if rider is not None and rider.status == RiderStatus.DELIVERING:
            rider.status = RiderStatus.IDLE
            self._session.commit()
            return True
        return False

    def _dispatch(self) -> DispatchService:
        return DispatchService(
            self._session,
            auto_apply=True,
            urgent_within_minutes=self._settings.dispatch_urgent_within_minutes,
            default_mode=self._settings.dispatch_default_mode,
        )

    def _next_order_no(self) -> str:
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        count = self._session.scalar(select(Order.id).order_by(Order.id.desc()).limit(1))
        suffix = (count or 1000) + 1
        return f"{stamp}-{suffix}"

    @staticmethod
    def to_read(order: Order):
        return OrderMapper.to_read(order)
