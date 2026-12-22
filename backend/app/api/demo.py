"""演示专用接口：显式确认后才重置江湾种子，不会在启动时自动清空。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.services.seed_service import SeedService


class DemoResetRequest(BaseModel):
    confirm: bool = Field(
        default=False,
        description="必须为 true。表示调用方确认这是演示重置，会覆盖当前库中的商家/骑手/订单。",
    )


class DemoResetResponse(BaseModel):
    message: str
    orders: int
    pending_dispatch: int
    merchants: int
    riders: int


class DemoRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/demo", tags=["demo"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.post("/reset", response_model=DemoResetResponse)
        def reset_demo(
            payload: DemoResetRequest,
            session: Session = Depends(session_dep),
        ) -> DemoResetResponse:
            if not payload.confirm:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="演示重置需要 confirm=true。未确认时不会改动当前数据。",
                )
            counts = SeedService(session).reset_demo_data()
            self._database.last_applied_dispatch_mode = None
            return DemoResetResponse(
                message=(
                    "已恢复江湾演示种子。待派单可直接在实验页对比三种策略；"
                    "此操作覆盖了当前库中的商家、骑手与订单。"
                ),
                **counts,
            )
