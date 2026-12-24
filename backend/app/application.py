"""FastAPI 应用工厂（纯 OOP 组装）。"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from sqlalchemy import text

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    DispatchRouter,
    HealthRouter,
    MerchantRouter,
    OrderRouter,
    RiderRouter,
    SimulationRouter,
)
from app.config import AppSettings, get_settings
from app.database import DatabaseManager


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class TakeawayApplication:
    """组装配置、数据库与路由，产出可运行的 FastAPI 实例。"""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or get_settings()
        self.database = DatabaseManager(self.settings)
        self.app = self._build_app()

    def _build_app(self) -> FastAPI:
        settings = self.settings
        database = self.database

        @asynccontextmanager
        async def lifespan(_: FastAPI) -> AsyncIterator[None]:
            database.create_tables()
            from app.services.seed_service import SeedService

            with database.session_factory() as session:
                seed_service = SeedService(session)
                seed_service.ensure_demo_data()
                # 演示库放置多日后时限过期：按整天顺延，避免"全部已超时"
                seed_service.ensure_fresh_due_times()
                # 配置了高德 Web 服务 Key 时，为种子/存量订单补齐真实路网路线
                # （幂等 + 缓存命中不耗配额；失败静默，不影响启动）
                from app.services.dispatch_service import DispatchService
                from app.services.route_service import AMapRouteService

                try:
                    service = DispatchService(
                        session,
                        auto_apply=False,
                        route_service=AMapRouteService(),
                    )
                    if service.routes_enabled:
                        service.refresh_real_routes()
                except Exception:
                    pass

            # 仿真时钟：每 10 秒两件事——
            # ① 按 ETA 自动推进配送状态（取餐中→已取餐→已送达）
            # ② 美团式批次派单：待派池攒批至窗口期满（或积压达上限）时，
            #    一次性批量派单——遗传调度一次优化一整批，实验对比也有真实对象
            logger = logging.getLogger(__name__)

            async def _simulation_ticker() -> None:
                from app.services.order_service import OrderService
                from app.services.dispatch_service import DispatchService

                while True:
                    await asyncio.sleep(10)
                    try:
                        with database.session_factory() as tick_session:
                            OrderService(tick_session).advance_auto_states()
                    except Exception as exc:
                        logger.warning("仿真状态推进失败（下轮重试）: %s", exc)
                    try:
                        if settings.auto_dispatch:
                            with database.session_factory() as tick_session:
                                oldest = tick_session.scalar(
                                    text(
                                        "select min(created_at) from orders "
                                        "where status = 'pending_dispatch'"
                                    )
                                )
                                pending_count = (
                                    tick_session.scalar(
                                        text(
                                            "select count(*) from orders "
                                            "where status = 'pending_dispatch'"
                                        )
                                    )
                                    or 0
                                )
                                should_dispatch = False
                                if isinstance(oldest, str):
                                    oldest = datetime.fromisoformat(oldest)
                                if oldest is not None and pending_count > 0:
                                    if oldest.tzinfo is None:
                                        oldest = oldest.replace(tzinfo=timezone.utc)
                                    age = (now_utc() - oldest).total_seconds()
                                    should_dispatch = (
                                        age >= settings.dispatch_batch_window_seconds
                                        or pending_count
                                        >= settings.dispatch_batch_max_pending
                                    )
                                if should_dispatch:
                                    logger.info(
                                        "批次派单：待派 %d 单（最早单已等待 %.0f 秒）",
                                        pending_count, age,
                                    )
                                    DispatchService(tick_session).replan(
                                        trigger="batch_window",
                                        mode=settings.dispatch_default_mode,
                                    )
                    except Exception as exc:
                        logger.warning("批次派单失败（下轮重试）: %s", exc)

            ticker_task = asyncio.create_task(_simulation_ticker())
            yield
            ticker_task.cancel()

        app = FastAPI(
            title=settings.app_name,
            version=settings.app_version,
            lifespan=lifespan,
        )
        # 骨架阶段开放 CORS；通配源不能与 credentials 同时开启（浏览器会拒）。
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        prefix = settings.api_prefix.rstrip("/")
        app.include_router(HealthRouter(settings).router)
        app.include_router(OrderRouter(database).router, prefix=prefix)
        app.include_router(RiderRouter(database).router, prefix=prefix)
        app.include_router(MerchantRouter(database).router, prefix=prefix)
        app.include_router(DispatchRouter(database).router, prefix=prefix)
        app.include_router(SimulationRouter(database).router, prefix=prefix)
        return app

    def create(self) -> FastAPI:
        return self.app
