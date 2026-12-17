"""调度服务：规则保底 / 贪心基线 / 遗传 PDPTW。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider
from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def _due_clock(value: datetime | None) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_SHANGHAI).strftime("%H:%M")


@dataclass(frozen=True)
class DispatchResult:
    message: str
    strategy: str
    assigned: int
    notes: list[str] = field(default_factory=list)


class DispatchService:
    """派单入口：DB 感知 → plan → 写回执行；遗传求解委托 app.dispatch.ga。"""

    def __init__(
        self,
        session: Session,
        *,
        genetic_config: GeneticConfig | None = None,
    ) -> None:
        self._session = session
        self._genetic_config = genetic_config

    def run(self, strategy: str = "rules_fallback") -> DispatchResult:
        key = (strategy or "rules_fallback").strip().lower()
        if key in {"rules_fallback", "rules", "rule"}:
            return self._assign_by_rules()
        if key in {"greedy", "grab"}:
            return self._assign_greedy()
        if key in {"genetic", "ga"}:
            return self._assign_by_genetic()
        return DispatchResult(
            message=f"未知策略 {strategy!r}，未执行派单。",
            strategy=strategy,
            assigned=0,
            notes=[],
        )

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "ga",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        """
        统一决策接口（handoff）：plan(..., mode=rules|ga|greedy) -> assignments。
        规则/贪心的纯函数路径供对比与单测；DB 写回仍走 run()。
        """
        key = (mode or "ga").strip().lower()
        if key in {"ga", "genetic"}:
            return GeneticPDPTWSolver(self._genetic_config).plan(
                orders, riders, merchants, mode="ga", now=now
            )
        if key in {"rules", "rules_fallback", "rule"}:
            return self._plan_rules(orders, riders, now=now)
        if key in {"greedy", "grab"}:
            return self._plan_greedy(orders, riders)
        raise ValueError(f"unsupported dispatch mode: {mode!r}")

    def run_placeholder(self, strategy: str = "rules_fallback") -> DispatchResult:
        """兼容旧调用名。"""
        return self.run(strategy)

    def _assign_by_genetic(self) -> DispatchResult:
        pending = self._pending_orders()
        riders = self._active_riders()
        if not pending:
            return DispatchResult(
                message="没有待派订单。待接单要先由商家填写出餐时间并接单。",
                strategy="genetic",
                assigned=0,
                notes=["没有待派订单。待接单要先由商家填写出餐时间并接单。"],
            )
        if not riders:
            return DispatchResult(
                message="没有可用骑手。",
                strategy="genetic",
                assigned=0,
                notes=["没有可用骑手。"],
            )

        now = datetime.now(timezone.utc)
        load = self._load_map(riders)
        plan_orders = [self._to_plan_order(order, now=now) for order in pending]
        plan_riders = [
            PlanRider(
                id=rider.id,
                name=rider.name,
                position=(
                    float(rider.grid_x if rider.grid_x is not None else 500.0),
                    float(rider.grid_y if rider.grid_y is not None else 400.0),
                ),
                active_load=load.get(rider.id, 0),
            )
            for rider in riders
        ]
        merchants = self._session.scalars(select(Merchant).order_by(Merchant.id)).all()
        plan_merchants = [
            PlanMerchant(
                id=m.id,
                name=m.name,
                position=(
                    float(m.grid_x if m.grid_x is not None else 0.0),
                    float(m.grid_y if m.grid_y is not None else 0.0),
                ),
            )
            for m in merchants
        ]

        assignments = self.plan(
            plan_orders,
            plan_riders,
            plan_merchants,
            mode="ga",
            now=now,
        )
        by_id = {order.id: order for order in pending}
        riders_by_id = {rider.id: rider for rider in riders}
        notes: list[str] = []
        assigned = 0
        for item in assignments:
            order = by_id.get(item.order_id)
            rider = riders_by_id.get(item.rider_id)
            if order is None or rider is None:
                continue
            order.rider_id = rider.id
            order.status = OrderStatus.DELIVERING
            order.progress = 0.08
            if item.delivery_eta is not None:
                order.eta_at = item.delivery_eta
            if item.route_stops:
                order.route_points = [
                    [stop.x, stop.y] for stop in item.route_stops
                ]
            rider.status = RiderStatus.DELIVERING
            assigned += 1
            due = _due_clock(order.required_delivery_at)
            late_flag = "（预计超时）" if item.overdue else ""
            notes.append(
                f"#{order.order_no} 要求 {due} 前送达，遗传派给{rider.name}"
                f"（序 {item.sequence + 1}）{late_flag}"
            )

        self._session.commit()
        overdue = sum(1 for item in assignments if item.overdue)
        return DispatchResult(
            message=f"遗传调度已派 {assigned} 单（预计超时 {overdue}）。",
            strategy="genetic",
            assigned=assigned,
            notes=notes,
        )

    def _to_plan_order(self, order: Order, *, now: datetime) -> PlanOrder:
        pickup = self._pickup_point(order)
        dropoff = self._dropoff_point(order)
        # Prep starts at merchant accept; we lack accepted_at, so approximate from
        # created_at. Never restart the full prep window from dispatch `now`
        # (that inflated waits on delayed replan and false overtime).
        ready_at = now
        if order.estimated_prep_minutes is not None:
            base = order.created_at
            if base.tzinfo is None:
                base = base.replace(tzinfo=timezone.utc)
            else:
                base = base.astimezone(timezone.utc)
            ready_at = base + timedelta(minutes=max(0, int(order.estimated_prep_minutes)))
            if ready_at < now:
                ready_at = now
        return PlanOrder(
            id=order.id,
            order_no=order.order_no,
            pickup=pickup,
            dropoff=dropoff,
            ready_at=ready_at,
            due_at=order.required_delivery_at,
            merchant_id=order.merchant_id,
        )

    def _dropoff_point(self, order: Order) -> tuple[float, float]:
        if order.dropoff_x is not None and order.dropoff_y is not None:
            return float(order.dropoff_x), float(order.dropoff_y)
        if order.route_points and len(order.route_points) >= 2:
            point = order.route_points[-1]
            return float(point[0]), float(point[1])
        px, py = self._pickup_point(order)
        return px + 80.0, py + 40.0

    def _plan_rules(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        *,
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        """规则保底的无副作用 plan：负载 → 距离；紧急 due 优先。"""
        _ = now
        if not orders or not riders:
            return []
        ranked_orders = sorted(
            orders,
            key=lambda o: (o.due_at is None, o.due_at or datetime.max.replace(tzinfo=timezone.utc), o.id),
        )
        loads = {rider.id: rider.active_load for rider in riders}
        assignments: list[Assignment] = []
        seq_by_rider: dict[int, int] = {rider.id: 0 for rider in riders}
        for order in ranked_orders:
            pick = min(
                riders,
                key=lambda rider: (
                    loads[rider.id],
                    math.hypot(
                        rider.position[0] - order.pickup[0],
                        rider.position[1] - order.pickup[1],
                    ),
                    rider.id,
                ),
            )
            assignments.append(
                Assignment(
                    order_id=order.id,
                    rider_id=pick.id,
                    sequence=seq_by_rider[pick.id],
                )
            )
            seq_by_rider[pick.id] += 1
            loads[pick.id] += 1
        return assignments

    def _plan_greedy(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
    ) -> list[Assignment]:
        if not orders or not riders:
            return []
        seq_by_rider: dict[int, int] = {rider.id: 0 for rider in riders}
        assignments: list[Assignment] = []
        for order in orders:
            pick = min(
                riders,
                key=lambda rider: (
                    math.hypot(
                        rider.position[0] - order.pickup[0],
                        rider.position[1] - order.pickup[1],
                    ),
                    rider.id,
                ),
            )
            assignments.append(
                Assignment(
                    order_id=order.id,
                    rider_id=pick.id,
                    sequence=seq_by_rider[pick.id],
                )
            )
            seq_by_rider[pick.id] += 1
        return assignments

    def _pending_orders(self) -> list[Order]:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .where(Order.status == OrderStatus.PENDING_DISPATCH)
            .order_by(Order.required_delivery_at.asc().nullslast(), Order.id.asc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def _active_riders(self) -> list[Rider]:
        stmt = select(Rider).where(Rider.status != RiderStatus.OFFLINE).order_by(Rider.id)
        return list(self._session.scalars(stmt).all())

    def _load_map(self, riders: list[Rider]) -> dict[int, int]:
        delivering = list(
            self._session.scalars(
                select(Order).where(Order.status == OrderStatus.DELIVERING)
            ).all()
        )
        load = {rider.id: 0 for rider in riders}
        for order in delivering:
            if order.rider_id in load:
                load[order.rider_id] += 1
        return load

    def _pickup_point(self, order: Order) -> tuple[float, float]:
        if order.pickup_x is not None and order.pickup_y is not None:
            return float(order.pickup_x), float(order.pickup_y)
        if order.route_points and len(order.route_points) >= 1:
            point = order.route_points[0]
            return float(point[0]), float(point[1])
        return 500.0, 400.0

    def _distance(self, rider: Rider, order: Order) -> float:
        px, py = self._pickup_point(order)
        rx = float(rider.grid_x if rider.grid_x is not None else 500.0)
        ry = float(rider.grid_y if rider.grid_y is not None else 400.0)
        return math.hypot(rx - px, ry - py)

    def _assign_by_rules(self) -> DispatchResult:
        pending = self._pending_orders()
        riders = self._active_riders()
        if not pending:
            return DispatchResult(
                message="没有待派订单。待接单要先由商家填写出餐时间并接单。",
                strategy="rules_fallback",
                assigned=0,
                notes=["没有待派订单。待接单要先由商家填写出餐时间并接单。"],
            )
        if not riders:
            return DispatchResult(
                message="没有可用骑手。",
                strategy="rules_fallback",
                assigned=0,
                notes=["没有可用骑手。"],
            )

        load = self._load_map(riders)
        notes: list[str] = []
        assigned = 0
        for order in pending:
            ranked = sorted(
                riders,
                key=lambda rider: (load[rider.id], self._distance(rider, order), rider.id),
            )
            pick = ranked[0]
            same_load = [r for r in ranked if load[r.id] == load[pick.id]]
            due = _due_clock(order.required_delivery_at)
            reason = (
                "在手单相同，离取餐点更近"
                if len(same_load) > 1
                else "在手单更少"
            )
            # 临近超时优先已体现在 pending 按 required_delivery_at 排序
            order.rider_id = pick.id
            order.status = OrderStatus.DELIVERING
            order.progress = 0.08
            pick.status = RiderStatus.DELIVERING
            load[pick.id] += 1
            assigned += 1
            notes.append(
                f"#{order.order_no} 要求 {due} 前送达，派给{pick.name}（临近超时优先后：{reason}）"
            )

        self._session.commit()
        return DispatchResult(
            message=f"规则保底已派 {assigned} 单。",
            strategy="rules_fallback",
            assigned=assigned,
            notes=notes,
        )

    def _assign_greedy(self) -> DispatchResult:
        """贪心基线：每单派给离取餐点最近的骑手（忽略负载）。"""
        pending = self._pending_orders()
        riders = self._active_riders()
        if not pending:
            return DispatchResult(
                message="没有待派订单。",
                strategy="greedy",
                assigned=0,
                notes=["没有待派订单。"],
            )
        if not riders:
            return DispatchResult(
                message="没有可用骑手。",
                strategy="greedy",
                assigned=0,
                notes=["没有可用骑手。"],
            )

        notes: list[str] = []
        assigned = 0
        for order in pending:
            pick = min(riders, key=lambda rider: (self._distance(rider, order), rider.id))
            due = _due_clock(order.required_delivery_at)
            order.rider_id = pick.id
            order.status = OrderStatus.DELIVERING
            order.progress = 0.08
            pick.status = RiderStatus.DELIVERING
            assigned += 1
            notes.append(
                f"#{order.order_no} 要求 {due} 前送达，贪心派给距取餐点最近的{pick.name}"
            )

        self._session.commit()
        return DispatchResult(
            message=f"贪心基线已派 {assigned} 单。",
            strategy="greedy",
            assigned=assigned,
            notes=notes,
        )
