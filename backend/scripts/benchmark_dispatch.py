"""调度智能体性能评估脚手架（纯内存，不依赖数据库）。

对同一批可复现实例分别运行 rules / greedy / ga 三种策略，
统一用同一时间模型回放路线，统计超时单数、总配送时长与求解耗时，
输出 Markdown 对比表——直接喂给实验报告 16.6 与演示视频。

用法（在 backend/ 下）:

    python -m scripts.benchmark_dispatch --seeds 8 --orders 12 --riders 5
    python -m scripts.benchmark_dispatch --out ../docs/benchmark-latest.md
"""

from __future__ import annotations

import argparse
import statistics
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.dispatch.ga import GeneticConfig, GeneticPDPTWSolver
from app.dispatch.geo import HaversineDistanceProvider
from app.dispatch.greedy import GreedyPlanner
from app.dispatch.rules import RulesPlanner
from app.dispatch.types import PlanOrder, PlanRider
from app.models.enums import OrderStatus
from app.simulation.catalog import SimulationCatalog
from app.simulation.generator import OrderGenerator
from app.simulation.geo import FUTIAN_FRAME, GeoPoint

STRATEGIES = ("rules", "greedy", "ga")


def build_instance(
    *,
    seed: int,
    order_count: int,
    rider_count: int,
) -> tuple[list[PlanOrder], list[PlanRider], datetime]:
    """构造一份可复现的纯内存规划实例（全部为待派单）。"""
    catalog = SimulationCatalog()
    generator = OrderGenerator(FUTIAN_FRAME, catalog)
    merchant_points = [m.point.as_tuple() for m in catalog.merchants]
    specs = generator.generate(
        seed=seed,
        count=order_count,
        merchant_points=merchant_points,
        status_weights={OrderStatus.PENDING_DISPATCH: 1.0},
    )
    base = OrderGenerator.DEMO_BASE_UTC
    orders = [
        PlanOrder(
            id=index + 1,
            order_no=spec.order_no,
            pickup=merchant_points[spec.merchant_index],
            dropoff=spec.dropoff.as_tuple(),
            ready_at=base,
            due_at=spec.required_delivery_at,
        )
        for index, spec in enumerate(specs)
    ]
    import random

    rng = random.Random((seed * 7919) % 1000)
    riders = [
        PlanRider(
            id=index + 1,
            name=r.name,
            position=r.point.as_tuple(),
            active_load=0,
        )
        for index, r in enumerate(catalog.riders[:rider_count])
    ]
    while len(riders) < rider_count:
        point = FUTIAN_FRAME.random_point(rng)
        riders.append(
            PlanRider(
                id=len(riders) + 1,
                name=f"机动骑手-{len(riders) + 1}",
                position=point.as_tuple(),
                active_load=0,
            )
        )
    return orders, riders, base


def replay_assignments(
    assignments,
    orders: list[PlanOrder],
    riders: list[PlanRider],
    *,
    speed_m_per_minute: float = 350.0,
    service_minutes: float = 1.0,
) -> tuple[int, float]:
    """统一时间模型回放：返回（超时单数, 总配送分钟数）。

    与 RouteEvaluator._replay_stops 相同的仿真口径，保证三策略可比。
    GA 的 route_stops 为取送交错的真实路线顺序；rules/greedy 为逐单 P→D。
    """
    provider = HaversineDistanceProvider()
    order_by_id = {order.id: order for order in orders}
    stops_by_rider: dict[int, list[tuple[int, str, object]]] = {}
    start_by_rider: dict[int, tuple[float, float]] = {}
    for item in assignments:
        if item.route_stops:
            stops_by_rider.setdefault(item.rider_id, []).extend(
                (stop.order_id, stop.kind, stop.eta) for stop in item.route_stops
            )
        else:
            stops_by_rider.setdefault(item.rider_id, []).extend(
                [(item.order_id, "pickup", None), (item.order_id, "dropoff", None)]
            )
    for rider in riders:
        start_by_rider[rider.id] = rider.position

    overtime = 0
    finish = None
    order_finish: dict[int, float] = {}
    base = OrderGenerator.DEMO_BASE_UTC
    for rider_id, stops in stops_by_rider.items():
        # GA 停靠点带 ETA：按 ETA 恢复真实交错路线；rules/greedy 保持逐单 P→D
        if any(eta is not None for _, _, eta in stops):
            stops = sorted(stops, key=lambda s: (s[2] is None, s[2]))
        t = base
        cur = start_by_rider.get(rider_id, FUTIAN_FRAME.center().as_tuple())
        for order_id, kind, _eta in stops:
            order = order_by_id[order_id]
            target = order.pickup if kind == "pickup" else order.dropoff
            travel = provider.distance_m(cur, target) / speed_m_per_minute
            t = t + timedelta(minutes=travel)
            if kind == "pickup":
                ready = order.ready_at or t
                if t < ready:
                    t = ready
                t = t + timedelta(minutes=service_minutes)
            else:
                t = t + timedelta(minutes=service_minutes)
                if order.due_at is not None and t > order.due_at:
                    overtime += 1
                # 每单送达时刻（分钟）：衡量单笔配送耗时
                order_finish[order_id] = (t - base).total_seconds() / 60.0
            cur = target
        finish = t if finish is None else max(finish, t)
    total_minutes = max(
        0.0,
        (finish - base).total_seconds() / 60.0 if finish is not None else 0.0,
    )
    per_order = list(order_finish.values())
    avg_per_order = round(statistics.mean(per_order), 1) if per_order else 0.0
    return overtime, total_minutes, avg_per_order


def run_benchmark(
    *,
    seeds: int,
    order_count: int,
    rider_count: int,
    ga_generations: int,
) -> list[dict]:
    rows: dict[str, list[dict]] = {name: [] for name in STRATEGIES}
    for seed in range(1, seeds + 1):
        orders, riders, base = build_instance(
            seed=seed,
            order_count=order_count,
            rider_count=rider_count,
        )
        planners = {
            "rules": RulesPlanner(),
            "greedy": GreedyPlanner(),
            "ga": GeneticPDPTWSolver(
                GeneticConfig(
                    generations=ga_generations,
                    time_budget_ms=2000,
                )
            ),
        }
        for name, planner in planners.items():
            started = time.perf_counter()
            assignments = planner.plan(orders, riders, mode=name, now=base)
            wall_ms = (time.perf_counter() - started) * 1000.0
            overtime, total_minutes, avg_per_order = replay_assignments(
                assignments, orders, riders
            )
            rows[name].append(
                {
                    "seed": seed,
                    "overtime": overtime,
                    "total_minutes": total_minutes,
                    "avg_per_order": avg_per_order,
                    "wall_ms": wall_ms,
                }
            )
    summary: list[dict] = []
    for name in STRATEGIES:
        items = rows[name]
        summary.append(
            {
                "strategy": name,
                "avg_overtime": statistics.mean(i["overtime"] for i in items),
                "avg_total_minutes": statistics.mean(i["total_minutes"] for i in items),
                "avg_per_order_minutes": statistics.mean(
                    i["avg_per_order"] for i in items
                ),
                "avg_wall_ms": statistics.mean(i["wall_ms"] for i in items),
                "seeds": seeds,
            }
        )
    return summary


def format_markdown(summary: list[dict], *, order_count: int, rider_count: int) -> str:
    lines = [
        "# 调度策略性能对比（benchmark_dispatch）",
        "",
        f"- 实例规模：{order_count} 待派单 × {rider_count} 骑手（深圳福田 GCJ-02 场景）",
        "- 口径：批次完成跨度 = 模拟开始到最后一个骑手完成最后一单（makespan）；"
        "平均每单配送时长 = 各单送达时刻均值。GA 预算 2s",
        "",
        "| 策略 | 平均超时单数 | 批次完成跨度(分) | 平均每单配送时长(分) | 平均耗时(ms) |",
        "|---|---|---|---|---|",
    ]
    label = {"rules": "规则保底", "greedy": "贪心基线", "ga": "遗传算法 GA"}
    for row in summary:
        lines.append(
            f"| {label[row['strategy']]} | {row['avg_overtime']:.2f} "
            f"| {row['avg_total_minutes']:.1f} "
            f"| {row['avg_per_order_minutes']:.1f} | {row['avg_wall_ms']:.0f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Dispatch strategy benchmark")
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--orders", type=int, default=12)
    parser.add_argument("--riders", type=int, default=5)
    parser.add_argument("--generations", type=int, default=80)
    parser.add_argument("--out", type=str, default=None, help="Markdown 输出路径")
    args = parser.parse_args()

    summary = run_benchmark(
        seeds=args.seeds,
        order_count=args.orders,
        rider_count=args.riders,
        ga_generations=args.generations,
    )
    report = format_markdown(summary, order_count=args.orders, rider_count=args.riders)
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"已写入 {args.out}")


if __name__ == "__main__":
    main()
