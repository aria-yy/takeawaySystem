"""Rules planner: ≥3 branches without a database."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.dispatch.rules import RulesPlanner
from app.dispatch.types import PlanOrder, PlanRider


def test_rules_branches_urgent_batch_and_nearest() -> None:
    planner = RulesPlanner(urgent_within_minutes=20)
    now = datetime.now(timezone.utc)
    riders = [
        PlanRider(id=1, name="R1", position=(0.0, 0.0), active_load=2),
        PlanRider(
            id=2,
            name="R2",
            position=(500.0, 500.0),
            active_load=1,
            serving_merchant_ids=frozenset({7}),
        ),
        PlanRider(id=3, name="R3", position=(110.0, 110.0), active_load=0),
    ]
    urgent = PlanOrder(
        id=10,
        order_no="U",
        pickup=(100.0, 100.0),
        dropoff=(120.0, 120.0),
        due_at=now + timedelta(minutes=5),
        merchant_id=1,
    )
    batch = PlanOrder(
        id=11,
        order_no="B",
        pickup=(480.0, 480.0),
        dropoff=(490.0, 490.0),
        due_at=now + timedelta(minutes=60),
        merchant_id=7,
    )
    normal = PlanOrder(
        id=12,
        order_no="N",
        pickup=(10.0, 10.0),
        dropoff=(20.0, 20.0),
        due_at=now + timedelta(minutes=90),
        merchant_id=9,
    )

    assignments = planner.plan(
        [urgent, batch, normal],
        riders,
        merchants=None,
        mode="rules",
        now=now,
    )
    by_order = {a.order_id: a for a in assignments}
    assert by_order[10].branch == "urgent"
    assert by_order[10].rider_id == 3
    assert by_order[11].branch == "batch_merchant"
    assert by_order[11].rider_id == 2
    # Branch 3：就近优先——R1 距取餐点最近（负载 2 < 上限 3）即被选中
    assert by_order[12].branch == "nearest"
    assert by_order[12].rider_id == 1


def test_rules_nearest_load_cap_defers_to_next_nearest() -> None:
    """最近骑手负载达到上限时，顺延给次近骑手（负载上限语义）。"""
    planner = RulesPlanner(urgent_within_minutes=60, max_load_per_rider=2)
    now = datetime.now(timezone.utc)
    riders = [
        PlanRider(id=1, name="R1", position=(0.0, 0.0), active_load=2),  # 已满
        PlanRider(id=2, name="R2", position=(60.0, 60.0), active_load=1),
    ]
    order = PlanOrder(
        id=20,
        order_no="N",
        pickup=(5.0, 5.0),
        dropoff=(15.0, 15.0),
        due_at=now + timedelta(minutes=90),
        merchant_id=9,
    )
    assignments = planner.plan([order], riders, merchants=None, mode="rules", now=now)
    assert len(assignments) == 1
    assert assignments[0].branch == "nearest"
    assert assignments[0].rider_id == 2  # 最近者负载满 → 顺延次近
    assert "顺延" in assignments[0].reason


def test_rules_sort_tolerates_naive_and_aware_due_at() -> None:
    """SQLite often returns naive datetimes; planners must not TypeError."""
    planner = RulesPlanner(urgent_within_minutes=20)
    now = datetime.now(timezone.utc)
    riders = [PlanRider(id=1, name="R1", position=(0.0, 0.0), active_load=0)]
    orders = [
        PlanOrder(
            id=1,
            order_no="aware",
            pickup=(0.0, 0.0),
            dropoff=(1.0, 1.0),
            due_at=now + timedelta(minutes=30),
        ),
        PlanOrder(
            id=2,
            order_no="naive",
            pickup=(10.0, 10.0),
            dropoff=(11.0, 11.0),
            due_at=(now + timedelta(minutes=40)).replace(tzinfo=None),
        ),
    ]
    assignments = planner.plan(orders, riders, mode="rules", now=now)
    assert len(assignments) == 2
    assert {a.order_id for a in assignments} == {1, 2}
