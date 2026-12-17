"""调度 REST：规则保底 / 贪心基线 / 遗传 PDPTW。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.services.dispatch_service import DispatchService


class DispatchRunRequest(BaseModel):
    strategy: str = Field(
        default="rules_fallback",
        description="策略名：rules_fallback | greedy | genetic（ga）",
    )


class DispatchRunResponse(BaseModel):
    message: str
    strategy: str
    assigned: int
    notes: list[str] = Field(default_factory=list)


class DispatchRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/dispatch", tags=["dispatch"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.post("/run", response_model=DispatchRunResponse)
        def run_dispatch(
            payload: DispatchRunRequest | None = None,
            session: Session = Depends(session_dep),
        ) -> DispatchRunResponse:
            body = payload or DispatchRunRequest()
            return self.run_dispatch(session, body.strategy)

    def run_dispatch(self, session: Session, strategy: str) -> DispatchRunResponse:
        result = DispatchService(session).run(strategy)
        return DispatchRunResponse(
            message=result.message,
            strategy=result.strategy,
            assigned=result.assigned,
            notes=list(result.notes),
        )
