"""SQLAlchemy 引擎与会话管理（类封装）。"""

from __future__ import annotations

from collections.abc import Generator
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import AppSettings
from app.models import Base  # noqa: F401 — 导入包以注册全部 ORM 模型


class DatabaseManager:
    """持有 Engine / SessionLocal，并提供依赖注入用会话。"""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker[Session]] = None
        # 进程内记住最近一次仿真 seed，供 GET /api/simulation/status 展示
        self.last_simulation_seed: Optional[int] = None
        # 最近一次实际落库派单所用策略（rules / greedy / ga）
        self.last_applied_dispatch_mode: Optional[str] = None

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            connect_args = {}
            if self._settings.database_url.startswith("sqlite"):
                connect_args["check_same_thread"] = False
            self._engine = create_engine(
                self._settings.database_url,
                echo=self._settings.database_echo,
                pool_pre_ping=True,
                connect_args=connect_args,
            )
        return self._engine

    @property
    def session_factory(self) -> sessionmaker[Session]:
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )
        return self._session_factory

    def create_tables(self) -> None:
        """骨架阶段：直接按模型建表；后续可换成 Alembic。"""
        Base.metadata.create_all(bind=self.engine)

    def session(self) -> Generator[Session, None, None]:
        db = self.session_factory()
        try:
            yield db
        finally:
            db.close()
