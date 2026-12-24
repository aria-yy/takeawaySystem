"""调度编排：感知 → plan → 自动派单；重规划钩子。

统一契约::

    plan(orders, riders, merchants, mode=\"rules|ga|greedy\") -> assignments[]

规则与贪心见 ``app.dispatch.rules`` / ``greedy``；遗传见 ``app.dispatch.ga``。
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.ga.chromosome import Chromosome
from app.dispatch.geo import HaversineDistanceProvider
from app.dispatch.greedy import GreedyPlanner
from app.dispatch.rules import RulesPlanner
from app.dispatch.types import Assignment, PlanMerchant, PlanOrder, PlanRider
from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider
from app.services.route_service import AMapRouteService
from app.simulation.geo import FUTIAN_FRAME, SZ_CENTER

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
    assignments: list[Assignment] = field(default_factory=list)
    trigger: Optional[str] = None
    applied: bool = True
    # 仅 ga 模式返回：GAPlanResult.to_dict()（收敛统计，报告 16.6）
    agent_stats: dict | None = None


class DispatchService:
    """派单入口：DB 感知 → plan → 写回执行。"""

    # 热启动缓存：order_id → rider_id（跨请求共享，进程级）
    _warm_cache: dict[int, int] = {}

    def __init__(
        self,
        session: Session,
        *,
        genetic_config: GeneticConfig | None = None,
        auto_apply: bool = True,
        urgent_within_minutes: int = 20,
        default_mode: str = "rules",
        route_service: "AMapRouteService | None" = None,
    ) -> None:
        self._session = session
        self._genetic_config = genetic_config
        self._auto_apply = auto_apply
        self._urgent_within_minutes = urgent_within_minutes
        self._default_mode = default_mode
        self._rules = RulesPlanner(urgent_within_minutes=urgent_within_minutes)
        self._greedy = GreedyPlanner()
        # 展示层真实路径规划（高德电动车路径规划 + 缓存 + 直线降级）
        self._routes = route_service or AMapRouteService()
        # 本轮派单的真实路线汇总（apply_assignments 累计，agent_stats 透出）
        self._route_summary = self._new_route_summary()
        # 实时路况系数（每次规划前拉取一次，90s 缓存）：决策层速度与落地层 ETA 共用
        self._traffic_factor = 1.0
        self._traffic_source = "not_queried"

    # ------------------------------------------------------------------
    # Public contract
    # ------------------------------------------------------------------

    @property
    def routes_enabled(self) -> bool:
        """高德真实路线规划是否已配置 Key。"""
        return self._routes.enabled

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
        canonical, assignments, notes, _ = self._plan_pending_core(mode)
        return canonical, assignments, notes

    def _prepare_plan_inputs(
        self, now: datetime
    ) -> tuple[list[Order], list[Rider], list[PlanOrder], list[PlanRider], list[PlanMerchant]]:
        """感知输入准备：待派池 + 骑手/商家快照（规划与对比共用）。"""
        pending = self.pending_pool()
        riders = self.active_riders()
        load, merchant_map = self._sensing_maps(riders)
        plan_orders = [self.to_plan_order(order, now=now) for order in pending]
        plan_riders = [
            PlanRider(
                id=rider.id,
                name=rider.name,
                position=(
                    float(rider.lng if rider.lng is not None else SZ_CENTER[0]),
                    float(rider.lat if rider.lat is not None else SZ_CENTER[1]),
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
                    float(m.lng if m.lng is not None else SZ_CENTER[0]),
                    float(m.lat if m.lat is not None else SZ_CENTER[1]),
                ),
            )
            for m in self.list_merchants()
        ]
        return pending, riders, plan_orders, plan_riders, plan_merchants

    def _plan_pending_core(
        self, mode: str = "rules"
    ) -> tuple[str, list[Assignment], list[str], dict | None]:
        """规划核心：返回 (mode, assignments, notes, agent_stats)。"""
        try:
            canonical = self._normalize_mode(mode)
        except ValueError:
            return mode, [], [f"未知策略 {mode!r}，未规划。"], None

        pending, riders, plan_orders, plan_riders, plan_merchants = (
            self._prepare_plan_inputs(datetime.now(timezone.utc))
        )
        if not pending:
            return canonical, [], ["没有待派订单。待接单要先由商家填写出餐时间并接单。"], None
        if not riders:
            return canonical, [], ["没有可用骑手。"], None

        now = datetime.now(timezone.utc)
        agent_stats: dict | None = None
        # 实时路况系数（一次规划只拉一次态势，90s 缓存）：
        # 决策层注入速度模型（拥堵→骑手变慢→更保守），落地层修正真实耗时与 ETA
        self._traffic_factor = self._routes.traffic_factor(self._traffic_bbox())
        self._traffic_source = self._routes.last_traffic()[1]
        self._route_summary["traffic_factor"] = self._traffic_factor
        self._route_summary["traffic_source"] = self._traffic_source
        if canonical == "ga":
            base_config = self._genetic_config or GeneticConfig()
            config = replace(
                base_config,
                speed_m_per_minute=base_config.speed_m_per_minute / self._traffic_factor,
            )
            warm = self._build_warm_chromosome(plan_orders, plan_riders)
            result = GeneticPDPTWSolver(config).solve_detailed(
                plan_orders,
                plan_riders,
                plan_merchants,
                mode="ga",
                now=now,
                warm_chromosome=warm,
            )
            assignments = result.assignments
            agent_stats = result.to_dict()
            agent_stats["traffic_factor"] = self._traffic_factor
        else:
            assignments = self.plan(
                plan_orders,
                plan_riders,
                plan_merchants,
                mode=canonical,
                now=now,
            )
        notes = self._assignment_notes(pending, riders, assignments, canonical)
        return canonical, assignments, notes, agent_stats

    def run(self, strategy: str = "rules", *, apply: bool | None = None) -> DispatchResult:
        should_apply = self._auto_apply if apply is None else apply
        try:
            canonical, assignments, notes, agent_stats = self._plan_pending_core(strategy)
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
                agent_stats=agent_stats,
            )

        if not should_apply:
            return DispatchResult(
                message=f"{canonical} 规划 {len(assignments)} 单（未落库）。",
                strategy=canonical,
                assigned=0,
                notes=notes,
                assignments=list(assignments),
                applied=False,
                agent_stats=agent_stats,
            )

        applied = self.apply_assignments(assignments)
        self._update_warm_cache(assignments)
        label = {
            "rules": "规则保底",
            "greedy": "贪心基线",
            "ga": "遗传算法",
        }.get(canonical, canonical)
        # 真实路线统计合入 agent_stats（GA 收敛统计之上追加 real_routes）
        real_stats = self.route_summary()
        merged_stats = dict(agent_stats) if agent_stats else {}
        merged_stats.update(real_stats)
        return DispatchResult(
            message=f"{label}已派 {applied} 单。",
            strategy=canonical,
            assigned=applied,
            notes=notes,
            assignments=list(assignments),
            applied=True,
            agent_stats=merged_stats,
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
        self._route_summary = self._new_route_summary()
        # 独立调用（如测试/补齐路径）时也保证拿到路况系数
        if self._traffic_source == "not_queried":
            self._traffic_factor = self._routes.traffic_factor(self._traffic_bbox())
            self._traffic_source = self._routes.last_traffic()[1]
        self._route_summary["traffic_factor"] = self._traffic_factor
        self._route_summary["traffic_source"] = self._traffic_source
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
            route_result = self._apply_real_route(rider, order)
            if route_result is not None and item.delivery_eta is None:
                # 真实耗时换算 ETA（高德骑行耗时 + 出餐等待上限取大者由模型负责）
                order.eta_at = datetime.now(timezone.utc) + timedelta(
                    minutes=route_result["duration_minutes"]
                )
            elif item.delivery_eta is not None:
                order.eta_at = item.delivery_eta
            if route_result is None and item.route_stops:
                order.route_points = [[stop.lng, stop.lat] for stop in item.route_stops]
            if order.eta_at is None:
                # ETA 兜底：路线降级（直线）时仍按估算耗时写入明确的 eta_at，
                # 自动送达判定（advance_auto_states）必须有时间依据，否则
                # 订单会永远停在已取餐状态
                est = self._routes.estimate_two_leg_minutes(
                    (float(rider.lng or SZ_CENTER[0]), float(rider.lat or SZ_CENTER[1])),
                    self._pickup_point(order),
                    self._dropoff_point(order),
                    traffic_factor=self._traffic_factor,
                )
                order.eta_at = datetime.now(timezone.utc) + timedelta(minutes=est)
                if order.pickup_eta_at is None:
                    # 取餐段约占两段总耗时的四成
                    order.pickup_eta_at = datetime.now(timezone.utc) + timedelta(
                        minutes=est * 0.4
                    )
            rider.status = RiderStatus.DELIVERING
            applied += 1
        self._session.commit()
        return applied

    def _apply_single_leg_route(self, order: Order) -> Optional[dict]:
        """无骑手订单的门店→送达点单段真实路线（预览）。"""
        pickup = self._pickup_point(order)
        dropoff = self._dropoff_point(order)
        if not self._routes.enabled:
            self._note_route_failed()
            return None
        try:
            leg = self._routes.plan_leg(pickup, dropoff)
        except Exception:
            self._note_route_failed()
            return None
        if leg.source != "amap":
            self._note_route_failed()
            return None
        order.route_points = leg.path
        order.real_distance_km = round(leg.distance_m / 1000.0, 2)
        order.real_duration_minutes = round(
            leg.duration_s / 60.0 * self._traffic_factor, 1
        )
        # 已取餐单刷新剩余段时同步写 eta_at（自动送达的判定依据）
        order.eta_at = datetime.now(timezone.utc) + timedelta(
            minutes=order.real_duration_minutes
        )
        summary = self._route_summary
        summary["legs_planned"] += 1
        summary["total_distance_m"] += leg.distance_m
        summary["total_duration_s"] += leg.duration_s
        if leg.api:
            summary.setdefault("apis", set()).add(leg.api)
        return {"path": leg.path, "distance_km": order.real_distance_km}

    def _apply_real_route(self, rider: Rider, order: Order) -> Optional[dict]:
        """骑手当前位置 → 门店 → 送达点 两段高德真实路径，写回订单并汇总统计。

        返回 {"path", "distance_km", "duration_minutes"}；失败返回 None
        （保持旧 route_points / 直线降级行为，并计入 _last_route_summary.failed）。
        """
        pickup = self._pickup_point(order)
        dropoff = self._dropoff_point(order)
        if not self._routes.enabled or rider.lng is None or rider.lat is None:
            self._note_route_failed()
            return None
        try:
            leg_a = self._routes.plan_leg(
                (float(rider.lng), float(rider.lat)), pickup
            )
            leg_b = self._routes.plan_leg(pickup, dropoff)
        except Exception:
            self._note_route_failed()
            return None
        if leg_a.source != "amap" or leg_b.source != "amap":
            self._note_route_failed()
            return None
        combined = leg_a.path[:-1] + leg_b.path
        distance_km = round((leg_a.distance_m + leg_b.distance_m) / 1000.0, 2)
        # 高德骑行基线耗时 × 实时路况系数（拥堵 → 更慢 → ETA 与超时率随之波动）
        pickup_minutes = leg_a.duration_s / 60.0 * self._traffic_factor
        duration_minutes = round(
            (leg_a.duration_s + leg_b.duration_s) / 60.0 * self._traffic_factor, 1
        )
        order.route_points = combined
        order.real_distance_km = distance_km
        order.real_duration_minutes = duration_minutes
        # 分段 ETA：骑手预计到店取餐 / 预计送达（eta_at 由 apply 统一写）
        order.pickup_eta_at = datetime.now(timezone.utc) + timedelta(minutes=pickup_minutes)
        summary = self._route_summary
        summary["legs_planned"] += 2
        summary["total_distance_m"] += leg_a.distance_m + leg_b.distance_m
        summary["total_duration_s"] += leg_a.duration_s + leg_b.duration_s
        summary.setdefault("apis", set())
        for leg in (leg_a, leg_b):
            if leg.api:
                summary["apis"].add(leg.api)
        return {
            "path": combined,
            "distance_km": distance_km,
            "duration_minutes": duration_minutes,
        }

    def _note_route_failed(self) -> None:
        self._route_summary["legs_failed"] += 1

    def refresh_real_routes(self) -> DispatchResult:
        """补齐存量订单的真实路线：配送中单重算两段，待派单算门店→送达点。

        幂等：已有真实路线且数据未变的订单会被缓存命中，不消耗配额。
        """
        self._route_summary = self._new_route_summary()
        self._traffic_factor = self._routes.traffic_factor(self._traffic_bbox())
        self._traffic_source = self._routes.last_traffic()[1]
        self._route_summary["traffic_factor"] = self._traffic_factor
        self._route_summary["traffic_source"] = self._traffic_source
        now = datetime.now(timezone.utc)
        delivering = list(
            self._session.scalars(
                select(Order).where(Order.status.in_([OrderStatus.DELIVERING, OrderStatus.PICKED_UP]))
            ).all()
        )
        pending = list(
            self._session.scalars(
                select(Order).where(Order.status == OrderStatus.PENDING_DISPATCH)
            ).all()
        )
        rider_rows = {
            r.id: r
            for r in self._session.scalars(select(Rider)).all()
        }
        refreshed = 0
        for order in delivering:
            rider = rider_rows.get(order.rider_id) if order.rider_id else None
            if rider is not None and order.status == OrderStatus.DELIVERING:
                # 取餐中：骑手尚未取餐，规划两段（骑手→门店→送达点）
                if self._apply_real_route(rider, order) is not None:
                    refreshed += 1
                continue
            # 已取餐（配送中）或无骑手：剩余路线 = 门店→送达点 单段
            # （美团语义：用户看到的是剩余配送里程，不含骑手已走过的取餐段）
            if self._apply_single_leg_route(order) is not None:
                refreshed += 1
        for order in pending:
            # 待派单无骑手：只规划门店→送达点一段真实路线做预览
            pickup = self._pickup_point(order)
            dropoff = self._dropoff_point(order)
            if not self._routes.enabled:
                self._note_route_failed()
                continue
            try:
                leg = self._routes.plan_leg(pickup, dropoff)
            except Exception:
                self._note_route_failed()
                continue
            if leg.source != "amap":
                self._note_route_failed()
                continue
            order.route_points = leg.path
            order.real_distance_km = round(leg.distance_m / 1000.0, 2)
            order.real_duration_minutes = round(
                leg.duration_s / 60.0 * self._traffic_factor, 1
            )
            summary = self._route_summary
            summary["legs_planned"] += 1
            summary["total_distance_m"] += leg.distance_m
            summary["total_duration_s"] += leg.duration_s
            if leg.api:
                summary.setdefault("apis", set()).add(leg.api)
            refreshed += 1
        self._session.commit()
        summary = self.route_summary()
        return DispatchResult(
            message=f"真实路线刷新完成：{refreshed} 单更新。",
            strategy="routes",
            assigned=refreshed,
            notes=[],
            applied=True,
            agent_stats=summary,
        )

    def _traffic_bbox(self) -> list[str]:
        """福田包围盒 → 交通态势瓦片列表（矩形对角线有限长，须分片）。"""
        lngs = [FUTIAN_FRAME.min_lng + (FUTIAN_FRAME.max_lng - FUTIAN_FRAME.min_lng) * i / 3 for i in range(4)]
        lats = [FUTIAN_FRAME.min_lat + (FUTIAN_FRAME.max_lat - FUTIAN_FRAME.min_lat) * i / 2 for i in range(3)]
        tiles = []
        for i in range(3):
            for j in range(2):
                tiles.append(
                    f"{lngs[i]:.4f},{lats[j]:.4f};{lngs[i + 1]:.4f},{lats[j + 1]:.4f}"
                )
        return tiles

    # ------------------------------------------------------------------
    # 真实路线统计（透出到 agent_stats）
    # ------------------------------------------------------------------

    @staticmethod
    def _new_route_summary() -> dict:
        return {
            "legs_planned": 0,
            "legs_failed": 0,
            "total_distance_m": 0.0,
            "total_duration_s": 0.0,
            "apis": set(),
        }

    def route_summary(self) -> dict:
        """把本轮真实路线汇总转成可序列化 dict（合入 agent_stats）。"""
        summary = self._route_summary
        apis = summary.get("apis") or set()
        return {
            "real_routes": {
                "legs_planned": summary["legs_planned"],
                "legs_failed": summary["legs_failed"],
                "total_distance_km": round(summary["total_distance_m"] / 1000.0, 2),
                "total_duration_minutes": round(
                    summary["total_duration_s"]
                    / 60.0
                    * self._traffic_factor,
                    1,
                ),
                "traffic_factor": self._traffic_factor,
                "traffic_source": self._traffic_source,
                "apis": sorted(apis),
                "enabled": self._routes.enabled,
            }
        }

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
            {
                "mode": "rules",
                "description": "规则保底（urgent / batch_merchant / nearest 就近+负载上限）",
            },
            {"mode": "greedy", "description": "贪心基线（最近取餐点）"},
            {"mode": "ga", "description": "遗传算法 PDPTW（超时优先 + 总配送时长）"},
        ]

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
                select(Order).where(Order.status.in_([OrderStatus.DELIVERING, OrderStatus.PICKED_UP]))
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
        if order.pickup_lng is not None and order.pickup_lat is not None:
            return float(order.pickup_lng), float(order.pickup_lat)
        if order.route_points and len(order.route_points) >= 1:
            point = order.route_points[0]
            return float(point[0]), float(point[1])
        return SZ_CENTER

    def _dropoff_point(self, order: Order) -> tuple[float, float]:
        if order.dropoff_lng is not None and order.dropoff_lat is not None:
            return float(order.dropoff_lng), float(order.dropoff_lat)
        if order.route_points and len(order.route_points) >= 2:
            point = order.route_points[-1]
            return float(point[0]), float(point[1])
        plng, plat = self._pickup_point(order)
        # 约 500 米偏移的缺省送达点
        return plng + 0.005, plat + 0.004

    # ------------------------------------------------------------------
    # 热启动：复用上一次 GA 的 order→rider 结果作为种子
    # ------------------------------------------------------------------

    def _build_warm_chromosome(
        self,
        plan_orders: Sequence[PlanOrder],
        plan_riders: Sequence[PlanRider],
    ) -> Chromosome | None:
        """把上次派单结果映射进本次求解空间（与 solver 内部排序对齐）。"""
        cache = DispatchService._warm_cache
        if not cache or not plan_orders or not plan_riders:
            return None
        rider_index = {rider.id: idx for idx, rider in enumerate(plan_riders)}
        clock = datetime.now(timezone.utc)
        ordered = sorted(
            enumerate(plan_orders),
            key=lambda pair: (
                pair[1].due_at is None,
                pair[1].due_at or clock,
                pair[1].id,
            ),
        )
        n = len(plan_orders)
        assignment: list[int | None] = [None] * n
        for pos, (_orig_idx, plan_order) in enumerate(ordered):
            cached_rider = cache.get(plan_order.id)
            if cached_rider in rider_index:
                assignment[pos] = rider_index[cached_rider]
        # 未缓存的订单 → 就近骑手（米）
        for pos, (_orig_idx, plan_order) in enumerate(ordered):
            if assignment[pos] is not None:
                continue
            assignment[pos] = min(
                range(len(plan_riders)),
                key=lambda idx: (
                    HaversineDistanceProvider().distance_m(
                        plan_riders[idx].position, plan_order.pickup
                    ),
                    idx,
                ),
            )
        return Chromosome(tuple(assignment), tuple(range(n)))

    def _update_warm_cache(self, assignments: Sequence[Assignment]) -> None:
        cache = DispatchService._warm_cache
        for item in assignments:
            cache[item.order_id] = item.rider_id
        # 防止缓存无限增长：超过上限时整表清空（演示场景足够）
        if len(cache) > 500:
            cache.clear()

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

    def compare_strategies(self) -> dict:
        """实验对比：同一批待派订单用三种策略各做一次真实规划（不落库）。

        统一口径回放（骑手恒速 350 m/min × 实时路况系数）计算
        超时单数、超时率、批次完成跨度与总行驶里程，供实验页一次
        点击展示三策略的真实差异。
        """
        now = datetime.now(timezone.utc)
        pending, riders, plan_orders, plan_riders, plan_merchants = (
            self._prepare_plan_inputs(now)
        )
        self._traffic_factor = self._routes.traffic_factor(self._traffic_bbox())
        self._traffic_source = self._routes.last_traffic()[1]

        strategies = []
        for mode in ("greedy", "rules", "ga"):
            ga_stats: dict | None = None
            if mode == "ga":
                warm = self._build_warm_chromosome(plan_orders, plan_riders)
                result = GeneticPDPTWSolver(self._genetic_config).solve_detailed(
                    plan_orders,
                    plan_riders,
                    plan_merchants,
                    mode="ga",
                    now=now,
                    warm_chromosome=warm,
                )
                assignments = result.assignments
                ga_stats = result.to_dict()
            else:
                planner = self._rules if mode == "rules" else self._greedy
                assignments = planner.plan(
                    plan_orders, plan_riders, plan_merchants, mode=mode, now=now
                )
            overtime, span_minutes, distance_km = self._replay_metrics(
                assignments, plan_orders, plan_riders, now
            )
            notes = self._assignment_notes(pending, riders, assignments, mode)
            strategies.append(
                {
                    "strategy": mode,
                    "assigned": len(assignments),
                    "late_count": overtime,
                    "overtime_rate": (
                        round(overtime / len(assignments), 3) if assignments else 0.0
                    ),
                    "total_distance_km": round(distance_km, 2),
                    "total_duration_minutes": round(span_minutes, 1),
                    "notes": notes[:2],
                    "agent_stats": ga_stats,
                }
            )
        return {"strategies": strategies, "pending_count": len(pending)}

    def _replay_metrics(
        self,
        assignments: Sequence[Assignment],
        plan_orders: Sequence[PlanOrder],
        plan_riders: Sequence[PlanRider],
        now: datetime,
    ) -> tuple[int, float, float]:
        """统一口径回放：按骑手恒速走完各自站点序列，统计超时/跨度/里程。

        GA 停靠点带 ETA 时按 ETA 恢复交错路线；规则/贪心按指派顺序逐单 P→D。
        返回（超时单数, 批次完成跨度分钟, 总行驶里程公里）。
        """
        provider = HaversineDistanceProvider()
        speed = 350.0
        service_minutes = 1.0
        order_by_id = {order.id: order for order in plan_orders}
        rider_pos = {rider.id: rider.position for rider in plan_riders}

        by_rider: dict[int, list[Assignment]] = {}
        for item in assignments:
            by_rider.setdefault(item.rider_id, []).append(item)

        overtime = 0
        finish = now
        distance_m = 0.0
        for rider_id, items in by_rider.items():
            t = now
            cur = rider_pos.get(rider_id, SZ_CENTER)
            stops: list[tuple[Assignment, object, object]] = []
            has_eta = any(
                stop.eta is not None for item in items for stop in item.route_stops
            )
            for item in sorted(items, key=lambda a: a.sequence):
                for stop in item.route_stops:
                    stops.append((item, stop, stop.eta))
            if has_eta:
                stops.sort(key=lambda s: (s[2] is None, s[2]))
            for item, stop, _eta in stops:
                order = order_by_id.get(stop.order_id)
                target = (stop.lng, stop.lat)
                travel = provider.distance_m(cur, target) / speed
                t = t + timedelta(minutes=travel)
                distance_m += provider.distance_m(cur, target)
                if stop.kind == "pickup":
                    ready = order.ready_at if order else None
                    if ready is not None and ready.tzinfo is None:
                        ready = ready.replace(tzinfo=timezone.utc)
                    if ready is not None and t < ready:
                        t = ready
                else:
                    if order is not None and order.due_at is not None:
                        due = order.due_at
                        if due.tzinfo is None:
                            due = due.replace(tzinfo=timezone.utc)
                        if t > due:
                            overtime += 1
                t = t + timedelta(minutes=service_minutes)
                cur = target
            finish = max(finish, t)
        span_minutes = max(0.0, (finish - now).total_seconds() / 60.0)
        return overtime, span_minutes, distance_m / 1000.0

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
            detail = item.reason or mode
            branch = f"{item.branch}: " if item.branch else ""
            notes.append(
                f"#{order.order_no} 要求 {due} 前送达，派给{rider.name}"
                f"（{branch}{detail}）"
            )
        return notes
