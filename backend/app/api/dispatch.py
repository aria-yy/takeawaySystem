"""调度 REST：plan / run / modes / replan。"""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import DatabaseManager
from app.services.dispatch_service import DispatchService


class AssignmentOut(BaseModel):
    order_id: int
    rider_id: int
    sequence: int
    reason: str = ""
    branch: str = ""
    overdue: bool = False


class DispatchRunRequest(BaseModel):
    strategy: Optional[str] = Field(
        default=None,
        description="兼容旧字段：rules_fallback | greedy | genetic",
    )
    mode: Optional[str] = Field(
        default=None,
        description="规范模式：rules | greedy | ga（优先于 strategy）",
    )
    apply: bool = Field(
        default=True,
        description="是否落库自动派单；false 时仅返回规划结果",
    )


class DispatchRunResponse(BaseModel):
    message: str
    strategy: str
    assigned: int
    notes: list[str] = Field(default_factory=list)
    assignments: list[AssignmentOut] = Field(default_factory=list)
    trigger: Optional[str] = None
    applied: bool = True
    # 仅 ga 模式返回：遗传求解收敛统计（generations/evaluations/score_history 等）
    agent_stats: Optional[dict] = None


class CompareStrategyOut(BaseModel):
    strategy: str
    assigned: int
    late_count: int
    overtime_rate: float
    total_distance_km: float
    total_duration_minutes: float
    notes: list[str] = Field(default_factory=list)
    agent_stats: Optional[dict] = None


class DispatchCompareResponse(BaseModel):
    strategies: list[CompareStrategyOut] = Field(default_factory=list)
    pending_count: int = 0


class DispatchModeOut(BaseModel):
    mode: str
    description: str


class DispatchPlanResponse(BaseModel):
    mode: str
    assignments: list[AssignmentOut] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    agent_stats: Optional[dict] = None


class DispatchRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/dispatch", tags=["dispatch"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _service(self, session: Session) -> DispatchService:
        settings = get_settings()
        return DispatchService(
            session,
            auto_apply=settings.auto_dispatch,
            urgent_within_minutes=settings.dispatch_urgent_within_minutes,
            default_mode=settings.dispatch_default_mode,
        )

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.get("/modes", response_model=list[DispatchModeOut])
        def list_modes(session: Session = Depends(session_dep)) -> list[DispatchModeOut]:
            return [DispatchModeOut(**item) for item in self._service(session).list_modes()]

        @self.router.post("/plan", response_model=DispatchPlanResponse)
        def plan_dispatch(
            payload: DispatchRunRequest | None = None,
            session: Session = Depends(session_dep),
        ) -> DispatchPlanResponse:
            body = payload or DispatchRunRequest()
            mode = body.mode or body.strategy or get_settings().dispatch_default_mode
            canonical, assignments, notes, agent_stats = (
                self._service(session)._plan_pending_core(mode)
            )
            return DispatchPlanResponse(
                mode=canonical,
                assignments=[self._assignment_out(a) for a in assignments],
                notes=list(notes),
                agent_stats=agent_stats,
            )

        @self.router.post("/run", response_model=DispatchRunResponse)
        def run_dispatch(
            payload: DispatchRunRequest | None = None,
            session: Session = Depends(session_dep),
        ) -> DispatchRunResponse:
            body = payload or DispatchRunRequest()
            mode = body.mode or body.strategy or "rules_fallback"
            return self.run_dispatch(session, mode, apply=body.apply)

        @self.router.post("/replan", response_model=DispatchRunResponse)
        def replan_dispatch(
            trigger: str = Query(default="manual", min_length=1, max_length=64),
            mode: Optional[str] = Query(default=None),
            session: Session = Depends(session_dep),
        ) -> DispatchRunResponse:
            result = self._service(session).replan(trigger=trigger, mode=mode)
            return self._to_response(result)

        @self.router.post("/compare", response_model=DispatchCompareResponse)
        def compare_strategies(session: Session = Depends(session_dep)) -> DispatchCompareResponse:
            """同一批待派订单三种策略各做一次真实规划（不落库），统一口径回放指标。"""
            data = self._service(session).compare_strategies()
            return DispatchCompareResponse(
                strategies=[CompareStrategyOut(**row) for row in data["strategies"]],
                pending_count=data["pending_count"],
            )

        @self.router.post("/refresh-routes", response_model=DispatchRunResponse)
        def refresh_routes(session: Session = Depends(session_dep)) -> DispatchRunResponse:
            """补齐存量订单的高德真实路线（配送中两段、待派单一段），幂等可重复调用。"""
            result = self._service(session).refresh_real_routes()
            return self._to_response(result)

    def run_dispatch(
        self,
        session: Session,
        strategy: str,
        *,
        apply: bool = True,
    ) -> DispatchRunResponse:
        result = self._service(session).run(strategy, apply=apply)
        return self._to_response(result)

    @staticmethod
    def _assignment_out(item) -> AssignmentOut:
        return AssignmentOut(
            order_id=item.order_id,
            rider_id=item.rider_id,
            sequence=item.sequence,
            reason=item.reason,
            branch=item.branch,
            overdue=item.overdue,
        )

    @classmethod
    def _to_response(cls, result) -> DispatchRunResponse:
        return DispatchRunResponse(
            message=result.message,
            strategy=result.strategy,
            assigned=result.assigned,
            notes=list(result.notes),
            assignments=[cls._assignment_out(a) for a in result.assignments],
            trigger=result.trigger,
            applied=result.applied,
            agent_stats=result.agent_stats,
        )
