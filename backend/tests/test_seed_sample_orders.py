"""启动种子：江湾演示 + SAMP50 调度对比样本，且重复启动幂等。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.application import TakeawayApplication
from app.config import AppSettings
from app.models import Base
from app.models.enums import OrderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider
from app.services.sample_dispatch_catalog import SampleDispatchCatalog
from app.services.seed_service import SeedService


def _session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def _sample_count(session) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.order_no.startswith("SAMP50-"))
        )
        or 0
    )


def test_catalog_has_at_least_fifty_covering_cases() -> None:
    catalog = SampleDispatchCatalog()
    rows = catalog.orders()
    assert len(rows) >= 50
    assert all(row.order_no.startswith("SAMP50-") for row in rows)
    tags = catalog.coverage_tags()
    shops = {row.shop for row in rows}
    assert len(shops) >= 6
    for label in (
        "近距",
        "远距",
        "已超时",
        "临近超时",
        "宽裕",
        "可拼单",
        "不可拼单",
        "午高峰",
        "晚高峰",
        "冷门时段",
    ):
        assert label in tags
    statuses = {row.status for row in rows}
    assert OrderStatus.PENDING_ACCEPT in statuses
    assert OrderStatus.PENDING_DISPATCH in statuses
    assert OrderStatus.DELIVERING in statuses


def test_startup_seed_writes_samples_and_keeps_demo() -> None:
    factory = _session_factory()
    with factory() as session:
        SeedService(session).ensure_startup_data()
        samples = _sample_count(session)
        assert samples >= 50
        demo = session.scalars(select(Order).where(Order.order_no == "1028")).first()
        assert demo is not None
        merchants = int(session.scalar(select(func.count()).select_from(Merchant)) or 0)
        riders = int(session.scalar(select(func.count()).select_from(Rider)) or 0)
        assert merchants >= 6
        assert riders >= 5


def test_restart_is_idempotent_and_keeps_user_orders() -> None:
    factory = _session_factory()
    with factory() as session:
        seed = SeedService(session)
        seed.ensure_startup_data()
        first = _sample_count(session)
        session.add(
            Order(
                order_no="USER-KEEP",
                status=OrderStatus.PENDING_ACCEPT,
                items_summary="用户自己的单",
                pickup_address="自取点",
                dropoff_address="自送点",
            )
        )
        session.commit()

        seed.ensure_startup_data()
        assert _sample_count(session) == first
        kept = session.scalars(select(Order).where(Order.order_no == "USER-KEEP")).one()
        assert kept.items_summary == "用户自己的单"
        total = int(session.scalar(select(func.count()).select_from(Order)) or 0)
        assert total == first + 8 + 1


def test_existing_samples_are_not_rewritten() -> None:
    factory = _session_factory()
    with factory() as session:
        SeedService(session).ensure_startup_data()
        sample = session.scalars(
            select(Order).where(Order.order_no == "SAMP50-P01")
        ).one()
        sample.items_summary = "用户改过的样本"
        session.commit()

        SeedService(session).ensure_startup_data()
        again = session.scalars(
            select(Order).where(Order.order_no == "SAMP50-P01")
        ).one()
        assert again.items_summary == "用户改过的样本"
        assert _sample_count(session) >= 50


def test_api_lifespan_exposes_sample_orders() -> None:
    settings = AppSettings(database_url="sqlite://", database_echo=False)
    wrapper = TakeawayApplication(settings)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    wrapper.database._engine = engine
    wrapper.database._session_factory = factory

    with TestClient(wrapper.app) as client:
        orders = client.get("/api/orders")
        assert orders.status_code == 200
        sample_nos = [
            item["order_no"]
            for item in orders.json()
            if str(item["order_no"]).startswith("SAMP50-")
        ]
        assert len(sample_nos) >= 50
        assert any(item["order_no"] == "1028" for item in orders.json())
