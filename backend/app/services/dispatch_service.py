"""调度编排：感知 → plan → 自动派单；重规划钩子。

统一契约::

    plan(orders, riders, merchants, mode=\"rules|ga|greedy\") -> assignments[]

规则与贪心见 ``app.dispatch.rules`` / ``greedy``；遗传见 ``app.dispatch.ga``。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.greedy import GreedyPlanner
from app.dispatch.rules import RulesPlanner
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider
from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider
from app.services.order_mapper import OrderMapper

_SHANGHAI = ZoneInfo("Asia/Shanghai")


def math_hypot(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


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
    assignments: list[Assignment] = field(default_factory=list)
    trigger: Optional[str] = None
    applied: bool = True


STRATEGY_CATALOG: tuple[dict[str, str], ...] = (
    {
        "mode": "greedy",
        "ui_key": "greedy",
        "name": "骑手抢单",
        "explanation": (
            "对照基线：每单派给距取餐点最近的骑手，不考虑在手单多少。"
            "容易让同一片区的骑手扎堆。"
        ),
    },
    {
        "mode": "rules",
        "ui_key": "rules_fallback",
        "name": "规则保底",
        "explanation": (
            "内部才按优先级选骑手：先看是否临近超时（约 20 分钟内），"
            "超时单派给最近骑手；否则若已有骑手在服务同一商家，优先同店拼单；"
            "再不然选在手单更少的骑手，负载相同再比谁离取餐点更近。"
        ),
    },
    {
        "mode": "ga",
        "ui_key": "genetic",
        "name": "遗传调度",
        "explanation": (
            "把「哪位骑手接哪些单」和「取送顺序」放在一起搜索，"
            "目标是先减少超时单，再缩短总配送时长。"
        ),
    },
)

COMPARE_RELATIONSHIP = (
    "骑手抢单、规则保底、遗传调度是三种可互换的派单策略，不是三层叠在一起跑。"
    "对比时对同一批待派订单分别规划，不会自动写库。"
    "只有点击某一策略的「执行」才会把那一种结果派出去。"
    "优先级只存在于规则保底内部，用来决定这一单派给谁。"
)

# 与前端 ruleCopy 共用的中文规则名。派单说明写给操作者看，不把英文分支键露出去。
BRANCH_LABELS: dict[str, str] = {
    "urgent": "临近超时",
    "batch_merchant": "同店拼单",
    "load_balance": "负载均衡",
    "greedy_nearest": "骑手抢单",
    "ga": "遗传调度",
}


def note_detail(branch: str, reason: str, mode: str) -> str:
    detail = reason or mode
    label = BRANCH_LABELS.get(branch)
    if not label:
        return detail
    if detail.startswith(label):
        return detail
    return f"{label}：{detail}"


class DispatchService:
    """派单入口：DB 感知 → plan → 写回执行。"""

    def __init__(
        self,
        session: Session,
        *,
        genetic_config: GeneticConfig | None = None,
        auto_apply: bool = True,
        urgent_within_minutes: int = 20,
        default_mode: str = "rules",
    ) -> None:
        self._session = session
        self._genetic_config = genetic_config
        self._auto_apply = auto_apply
        self._urgent_within_minutes = urgent_within_minutes
        self._default_mode = default_mode
        self._rules = RulesPlanner(urgent_within_minutes=urgent_within_minutes)
        self._greedy = GreedyPlanner()

    # ------------------------------------------------------------------
    # Public contract
    # ------------------------------------------------------------------

    def plan(
        self,
        orders: Sequence[PlanOrder],
        riders: Sequence[PlanRider],
        merchants: Sequence[PlanMerchant] | None = None,
        *,
        mode: str = "rules",
        now: Optional[datetime] = None,
    ) -> list[Assignment]:
        """统一决策接口：plan(..., mode=rules|ga|greedy) -> assignments。"""
        key = (mode or "rules").strip().lower()
        if key in {"ga", "genetic"}:
            return GeneticPDPTWSolver(self._genetic_config).plan(
                orders, riders, merchants, mode="ga", now=now
            )
        if key in {"rules", "rules_fallback", "rule"}:
            return self._rules.plan(
                orders, riders, merchants, mode="rules", now=now
            )
        if key in {"greedy", "grab"}:
            return self._greedy.plan(
                orders, riders, merchants, mode="greedy", now=now
            )
        raise ValueError(f"unsupported dispatch mode: {mode!r}")

    def plan_pending(self, mode: str = "rules") -> tuple[str, list[Assignment], list[str]]:
        """对当前待派池做一次规划（不落库）。"""
        try:
            canonical = self._normalize_mode(mode)
        except ValueError:
            return mode, [], [f"未知策略 {mode!r}，未规划。"]

        pending = self.pending_pool()
        riders = self.active_riders()
        if not pending:
            return canonical, [], ["没有待派订单。待接单要先由商家填写出餐时间并接单。"]
        if not riders:
            return canonical, [], ["没有可用骑手。"]

        now = datetime.now(timezone.utc)
        load, merchant_map = self._sensing_maps(riders)
        plan_orders = [self.to_plan_order(order, now=now) for order in pending]
        plan_riders = [
            PlanRider(
                id=rider.id,
                name=rider.name,
                position=(
                    float(rider.grid_x if rider.grid_x is not None else 500.0),
                    float(rider.grid_y if rider.grid_y is not None else 400.0),
                ),
                active_load=load.get(rider.id, 0),
                serving_merchant_ids=frozenset(merchant_map.get(rider.id, ())),
            )
            for rider in riders
        ]
        plan_merchants = [
            PlanMerchant(
                id=m.id,
                name=m.name,
                position=(
                    float(m.grid_x if m.grid_x is not None else 0.0),
                    float(m.grid_y if m.grid_y is not None else 0.0),
                ),
            )
            for m in self.list_merchants()
        ]
        assignments = self.plan(
            plan_orders,
            plan_riders,
            plan_merchants,
            mode=canonical,
            now=now,
        )
        notes = self._assignment_notes(pending, riders, assignments, canonical)
        return canonical, assignments, notes

    def run(self, strategy: str = "rules", *, apply: bool | None = None) -> DispatchResult:
        should_apply = self._auto_apply if apply is None else apply
        try:
            canonical, assignments, notes = self.plan_pending(strategy)
        except ValueError:
            return DispatchResult(
                message=f"未知策略 {strategy!r}，未执行派单。",
                strategy=strategy,
                assigned=0,
                notes=[],
                applied=False,
            )

        if not assignments:
            return DispatchResult(
                message=notes[0] if notes else "没有可派订单。",
                strategy=canonical,
                assigned=0,
                notes=notes,
                assignments=[],
                applied=False,
            )

        if not should_apply:
            return DispatchResult(
                message=f"{canonical} 规划 {len(assignments)} 单（未落库）。",
                strategy=canonical,
                assigned=0,
                notes=notes,
                assignments=list(assignments),
                applied=False,
            )

        applied = self.apply_assignments(assignments)
        label = {
            "rules": "规则保底",
            "greedy": "骑手抢单",
            "ga": "遗传调度",
        }.get(canonical, canonical)
        return DispatchResult(
            message=f"{label}已派 {applied} 单。",
            strategy=canonical,
            assigned=applied,
            notes=notes,
            assignments=list(assignments),
            applied=True,
        )

    def run_placeholder(self, strategy: str = "rules_fallback") -> DispatchResult:
        return self.run(strategy)

    def replan(
        self,
        trigger: str,
        mode: str | None = None,
        *,
        apply: bool | None = None,
    ) -> DispatchResult:
        result = self.run(mode or self._default_mode, apply=apply)
        return DispatchResult(
            message=result.message,
            strategy=result.strategy,
            assigned=result.assigned,
            notes=list(result.notes),
            assignments=list(result.assignments),
            trigger=trigger,
            applied=result.applied,
        )

    def apply_assignments(self, assignments: Sequence[Assignment]) -> int:
        if not assignments:
            return 0
        order_ids = [a.order_id for a in assignments]
        rider_ids = {a.rider_id for a in assignments}
        orders = {
            o.id: o
            for o in self._session.scalars(select(Order).where(Order.id.in_(order_ids))).all()
        }
        riders = {
            r.id: r
            for r in self._session.scalars(select(Rider).where(Rider.id.in_(rider_ids))).all()
        }
        applied = 0
        for item in assignments:
            order = orders.get(item.order_id)
            rider = riders.get(item.rider_id)
            if order is None or rider is None:
                continue
            if order.status != OrderStatus.PENDING_DISPATCH:
                continue
            order.rider_id = rider.id
            order.status = OrderStatus.DELIVERING
            if order.progress is None or order.progress < 0.08:
                order.progress = 0.08
            if item.delivery_eta is not None:
                order.eta_at = item.delivery_eta
            # 规划器的 route_stops 目前只有取/送两点。已有沿街折线时保留，
            # 避免派单把 #1033 这类五点路线收成斜穿街区的直线。
            existing = order.route_points
            keep_polyline = isinstance(existing, list) and len(existing) >= 3
            if item.route_stops and not keep_polyline:
                order.route_points = [[stop.x, stop.y] for stop in item.route_stops]
            rider.status = RiderStatus.DELIVERING
            applied += 1
        self._session.commit()
        return applied

    # ------------------------------------------------------------------
    # Sensing
    # ------------------------------------------------------------------

    def pending_pool(self) -> list[Order]:
        stmt = (
            select(Order)
            .options(joinedload(Order.merchant), joinedload(Order.rider))
            .where(Order.status == OrderStatus.PENDING_DISPATCH)
            .order_by(Order.required_delivery_at.asc().nullslast(), Order.id.asc())
        )
        return list(self._session.scalars(stmt).unique().all())

    def active_riders(self) -> list[Rider]:
        stmt = select(Rider).where(Rider.status != RiderStatus.OFFLINE).order_by(Rider.id)
        return list(self._session.scalars(stmt).all())

    def list_merchants(self) -> list[Merchant]:
        return list(self._session.scalars(select(Merchant).order_by(Merchant.id)).all())

    def list_modes(self) -> list[dict[str, str]]:
        return [
            {"mode": item["mode"], "description": f"{item['name']}：{item['explanation']}"}
            for item in STRATEGY_CATALOG
        ]

    def compare_pending(self) -> dict:
        """对同一批待派订单分别规划三种策略，不落库。"""
        pending = self.pending_pool()
        riders = self.active_riders()
        rider_by_id = {rider.id: rider for rider in riders}
        order_by_id = {order.id: order for order in pending}
        strategies: list[dict] = []
        for item in STRATEGY_CATALOG:
            canonical, assignments, notes = self.plan_pending(item["mode"])
            metrics = self._plan_metrics(pending, riders, assignments)
            strategies.append(
                {
                    "strategy": canonical,
                    "ui_key": item["ui_key"],
                    "name": item["name"],
                    "explanation": item["explanation"],
                    "assigned": len(assignments),
                    "late_count": metrics["late_count"],
                    "overtime_rate": metrics["overtime_rate"],
                    "total_distance_km": metrics["total_distance_km"],
                    "total_duration_minutes": metrics["total_duration_minutes"],
                    "notes": list(notes),
                    "assignments": [
                        {
                            "order_id": row.order_id,
                            "order_no": (
                                order_by_id[row.order_id].order_no
                                if row.order_id in order_by_id
                                else str(row.order_id)
                            ),
                            "rider_id": row.rider_id,
                            "rider_name": (
                                rider_by_id[row.rider_id].name
                                if row.rider_id in rider_by_id
                                else str(row.rider_id)
                            ),
                            "sequence": row.sequence,
                            "reason": row.reason,
                            "branch": row.branch,
                            "overdue": row.overdue,
                        }
                        for row in assignments
                    ],
                }
            )
        return {
            "applied": False,
            "source": "api_plan",
            "pending_count": len(pending),
            "relationship": COMPARE_RELATIONSHIP,
            "strategies": strategies,
        }

    def _plan_metrics(
        self,
        orders: Sequence[Order],
        riders: Sequence[Rider],
        assignments: Sequence[Assignment],
    ) -> dict:
        if not assignments:
            return {
                "late_count": 0,
                "overtime_rate": None,
                "total_distance_km": 0.0,
                "total_duration_minutes": None,
            }
        order_by_id = {order.id: order for order in orders}
        rider_by_id = {rider.id: rider for rider in riders}
        now = datetime.now(timezone.utc)
        late_count = 0
        scored = 0
        total_km = 0.0
        duration_sum = 0.0
        duration_n = 0
        speed = 80.0
        for item in assignments:
            order = order_by_id.get(item.order_id)
            rider = rider_by_id.get(item.rider_id)
            if order is None:
                continue
            route = OrderMapper._resolve_route(order)
            total_km += OrderMapper._distance_km(route)
            eta = item.delivery_eta
            if eta is None and rider is not None:
                pickup = self._pickup_point(order)
                dropoff = self._dropoff_point(order)
                start = (
                    float(rider.grid_x if rider.grid_x is not None else 500.0),
                    float(rider.grid_y if rider.grid_y is not None else 400.0),
                )
                travel = (
                    math_hypot(start, pickup) + math_hypot(pickup, dropoff)
                ) / speed
                eta = now + timedelta(minutes=travel + 2.0)
            late = bool(item.overdue)
            due = order.required_delivery_at
            if due is not None and eta is not None:
                if due.tzinfo is None:
                    due = due.replace(tzinfo=timezone.utc)
                if eta.tzinfo is None:
                    eta = eta.replace(tzinfo=timezone.utc)
                late = late or eta > due
                duration_sum += max(0.0, (eta - now).total_seconds() / 60.0)
                duration_n += 1
                scored += 1
            elif item.overdue:
                late = True
                scored += 1
            if late:
                late_count += 1
        return {
            "late_count": late_count,
            "overtime_rate": (late_count / scored) if scored else None,
            "total_distance_km": round(total_km, 1),
            "total_duration_minutes": round(duration_sum, 1) if duration_n else None,
        }

    def to_plan_order(self, order: Order, *, now: datetime) -> PlanOrder:
        pickup = self._pickup_point(order)
        dropoff = self._dropoff_point(order)
        # Prep starts at merchant accept; we lack accepted_at, so approximate from
        # created_at. Never restart the full prep window from dispatch `now`.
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
        due_at = order.required_delivery_at
        if due_at is not None and due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        return PlanOrder(
            id=order.id,
            order_no=order.order_no,
            pickup=pickup,
            dropoff=dropoff,
            ready_at=ready_at,
            due_at=due_at,
            merchant_id=order.merchant_id,
        )

    def _sensing_maps(
        self,
        riders: Sequence[Rider],
    ) -> tuple[dict[int, int], dict[int, set[int]]]:
        delivering = list(
            self._session.scalars(
                select(Order).where(Order.status == OrderStatus.DELIVERING)
            ).all()
        )
        load = {rider.id: 0 for rider in riders}
        merchants: dict[int, set[int]] = defaultdict(set)
        for order in delivering:
            if order.rider_id in load:
                load[order.rider_id] += 1
            if order.rider_id is not None and order.merchant_id is not None:
                merchants[order.rider_id].add(order.merchant_id)
        return load, merchants

    def _pickup_point(self, order: Order) -> tuple[float, float]:
        if order.pickup_x is not None and order.pickup_y is not None:
            return float(order.pickup_x), float(order.pickup_y)
        if order.route_points and len(order.route_points) >= 1:
            point = order.route_points[0]
            return float(point[0]), float(point[1])
        return 500.0, 400.0

    def _dropoff_point(self, order: Order) -> tuple[float, float]:
        if order.dropoff_x is not None and order.dropoff_y is not None:
            return float(order.dropoff_x), float(order.dropoff_y)
        if order.route_points and len(order.route_points) >= 2:
            point = order.route_points[-1]
            return float(point[0]), float(point[1])
        px, py = self._pickup_point(order)
        return px + 80.0, py + 40.0

    @staticmethod
    def _normalize_mode(mode: str | None) -> str:
        key = (mode or "rules").strip().lower()
        aliases = {
            "rules": "rules",
            "rule": "rules",
            "rules_fallback": "rules",
            "greedy": "greedy",
            "grab": "greedy",
            "ga": "ga",
            "genetic": "ga",
        }
        if key not in aliases:
            raise ValueError(key)
        return aliases[key]

    def _assignment_notes(
        self,
        orders: Sequence[Order],
        riders: Sequence[Rider],
        assignments: Sequence[Assignment],
        mode: str,
    ) -> list[str]:
        by_order = {o.id: o for o in orders}
        by_rider = {r.id: r for r in riders}
        notes: list[str] = []
        for item in assignments:
            order = by_order.get(item.order_id)
            rider = by_rider.get(item.rider_id)
            if order is None or rider is None:
                continue
            due = _due_clock(order.required_delivery_at)
            detail = note_detail(item.branch, item.reason, mode)
            notes.append(
                f"#{order.order_no} 要求 {due} 前送达，派给{rider.name}"
                f"（{detail}）"
            )
        return notes
