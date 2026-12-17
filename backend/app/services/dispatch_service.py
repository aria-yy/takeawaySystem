"""调度服务：规则保底 / 贪心基线；遗传算法仍为占位。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.enums import OrderStatus, RiderStatus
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
    """最小可用派单：规则保底与贪心；不做遗传求解。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def run(self, strategy: str = "rules_fallback") -> DispatchResult:
        key = (strategy or "rules_fallback").strip().lower()
        if key in {"rules_fallback", "rules", "rule"}:
            return self._assign_by_rules()
        if key in {"greedy", "grab"}:
            return self._assign_greedy()
        if key in {"genetic", "ga"}:
            return DispatchResult(
                message="遗传调度引擎尚未实现；请先用规则保底或贪心基线。",
                strategy="genetic",
                assigned=0,
                notes=["遗传算法占位：未改写任何订单。"],
            )
        return DispatchResult(
            message=f"未知策略 {strategy!r}，未执行派单。",
            strategy=strategy,
            assigned=0,
            notes=[],
        )

    def run_placeholder(self, strategy: str = "rules_fallback") -> DispatchResult:
        """兼容旧调用名。"""
        return self.run(strategy)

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
