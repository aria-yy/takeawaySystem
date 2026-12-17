"""SimulationService 内存库集成测试。"""

from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base
from app.models.enums import RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider
from app.simulation.service import SimulationService


def _session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return factory()


def test_seed_scenario_reproducible_and_clears() -> None:
    session = _session()
    service = SimulationService(session)
    first = service.seed_scenario(seed=7, merchant_count=6, rider_count=5, order_count=4)
    assert first.cleared is True
    assert len(first.merchants) == 6
    assert len(first.riders) == 5
    assert len(first.orders) == 4
    assert first.merchants[0].name == "小满饭堂（滨江店）"
    assert first.riders[0].name == "赵宁"

    second = service.seed_scenario(seed=7, merchant_count=6, rider_count=5, order_count=4)
    assert [m.name for m in first.merchants] == [m.name for m in second.merchants]
    assert [(m.grid_x, m.grid_y) for m in first.merchants] == [
        (m.grid_x, m.grid_y) for m in second.merchants
    ]
    assert [o.order_no for o in first.orders] == [o.order_no for o in second.orders]
    assert [o.items_summary for o in first.orders] == [o.items_summary for o in second.orders]
    assert [o.dropoff_address for o in first.orders] == [
        o.dropoff_address for o in second.orders
    ]
    assert [(o.dropoff_x, o.dropoff_y) for o in first.orders] == [
        (o.dropoff_x, o.dropoff_y) for o in second.orders
    ]
    assert [o.required_delivery_at for o in first.orders] == [
        o.required_delivery_at for o in second.orders
    ]
    assert [o.status for o in first.orders] == [o.status for o in second.orders]

    snap = service.status(seed=7)
    assert snap.merchant_count == 6
    assert snap.rider_count == 5
    assert snap.order_count == 4
    assert snap.map["width"] == 1000.0


def test_generate_orders_and_place() -> None:
    session = _session()
    service = SimulationService(session)
    service.seed_scenario(seed=3, merchant_count=3, rider_count=2, order_count=0)

    generated = service.generate_orders(seed=99, count=3)
    assert len(generated.orders) == 3
    assert all(o.merchant_id is not None for o in generated.orders)

    merchants = list(session.scalars(select(Merchant)).all())
    riders = list(session.scalars(select(Rider)).all())
    placed = service.place_entities(
        seed=11,
        merchants=[{"id": merchants[0].id, "grid_x": 120, "grid_y": 220}],
        riders=[{"id": riders[0].id, "grid_x": 300, "grid_y": 400, "status": "idle"}],
    )
    assert placed.merchants[0].grid_x == 120
    assert placed.riders[0].grid_y == 400
    assert placed.riders[0].status == RiderStatus.IDLE

    # 随机落点：仅给数量语义的占位对象（无坐标，靠 seed）
    created = service.place_entities(
        seed=12,
        merchants=[{"name": "临时档口"}],
        riders=[{"name": "临时骑手"}],
    )
    assert any(m.name == "临时档口" for m in created.merchants)
    assert any(r.name == "临时骑手" for r in created.riders)
    assert session.scalar(select(Order.id).limit(1)) is not None
