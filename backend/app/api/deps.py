"""共享依赖工具（会话工厂由 DatabaseManager 提供）。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from sqlalchemy.orm import Session

from app.database import DatabaseManager


def make_session_dependency(
    database: DatabaseManager,
) -> Callable[[], Generator[Session, None, None]]:
    def get_session() -> Generator[Session, None, None]:
        yield from database.session()

    return get_session
