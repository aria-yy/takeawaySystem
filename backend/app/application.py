"""FastAPI 应用工厂（纯 OOP 组装）。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    DemoRouter,
    DispatchRouter,
    HealthRouter,
    MerchantRouter,
    OrderRouter,
    RiderRouter,
    SimulationRouter,
)
from app.config import AppSettings, get_settings
from app.database import DatabaseManager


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
                SeedService(session).ensure_startup_data()
            yield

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
        app.include_router(DemoRouter(database).router, prefix=prefix)
        return app

    def create(self) -> FastAPI:
        return self.app
