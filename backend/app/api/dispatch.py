"""调度 REST：plan / run / modes / replan。"""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import DatabaseManager
from app.models.enums import OrderStatus
from app.models.order import Order
from app.services.dispatch_service import COMPARE_RELATIONSHIP, STRATEGY_CATALOG, DispatchService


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


class DispatchModeOut(BaseModel):
    mode: str
    description: str


class DispatchPlanResponse(BaseModel):
    mode: str
    assignments: list[AssignmentOut] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class CompareAssignmentOut(BaseModel):
    order_id: int
    order_no: str
    rider_id: int
    rider_name: str
    sequence: int
    reason: str = ""
    branch: str = ""
    overdue: bool = False


class CompareStrategyOut(BaseModel):
    strategy: str
    ui_key: str
    name: str
    explanation: str
    assigned: int
    late_count: int = 0
    overtime_rate: Optional[float] = None
    total_distance_km: Optional[float] = None
    total_duration_minutes: Optional[float] = None
    notes: list[str] = Field(default_factory=list)
    assignments: list[CompareAssignmentOut] = Field(default_factory=list)


class DispatchCompareResponse(BaseModel):
    applied: bool = False
    source: str = "api_plan"
    pending_count: int = 0
    relationship: str = COMPARE_RELATIONSHIP
    strategies: list[CompareStrategyOut] = Field(default_factory=list)


class DispatchStatusResponse(BaseModel):
    pending_accept: int
    pending_dispatch: int
    delivering: int
    last_applied_mode: Optional[str] = None
    last_applied_name: Optional[str] = None
    auto_dispatch: bool
    relationship: str = COMPARE_RELATIONSHIP
    strategies: list[DispatchModeOut] = Field(default_factory=list)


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

        @self.router.get("/status", response_model=DispatchStatusResponse)
        def dispatch_status(
            session: Session = Depends(session_dep),
        ) -> DispatchStatusResponse:
            settings = get_settings()
            counts = {
                status: session.scalar(
                    select(func.count()).select_from(Order).where(Order.status == status)
                )
                or 0
                for status in (
                    OrderStatus.PENDING_ACCEPT,
                    OrderStatus.PENDING_DISPATCH,
                    OrderStatus.DELIVERING,
                )
            }
            last_mode = self._database.last_applied_dispatch_mode
            last_name = next(
                (item["name"] for item in STRATEGY_CATALOG if item["mode"] == last_mode),
                last_mode,
            )
            return DispatchStatusResponse(
                pending_accept=int(counts[OrderStatus.PENDING_ACCEPT]),
                pending_dispatch=int(counts[OrderStatus.PENDING_DISPATCH]),
                delivering=int(counts[OrderStatus.DELIVERING]),
                last_applied_mode=last_mode,
                last_applied_name=last_name,
                auto_dispatch=settings.auto_dispatch,
                strategies=[
                    DispatchModeOut(mode=item["mode"], description=item["explanation"])
                    for item in STRATEGY_CATALOG
                ],
            )

        @self.router.post("/compare", response_model=DispatchCompareResponse)
        def compare_dispatch(
            session: Session = Depends(session_dep),
        ) -> DispatchCompareResponse:
            payload = self._service(session).compare_pending()
            return DispatchCompareResponse(
                applied=False,
                source=payload["source"],
                pending_count=payload["pending_count"],
                relationship=payload["relationship"],
                strategies=[
                    CompareStrategyOut(
                        **{
                            **row,
                            "assignments": [
                                CompareAssignmentOut(**item)
                                for item in row["assignments"]
                            ],
                        }
                    )
                    for row in payload["strategies"]
                ],
            )

        @self.router.post("/plan", response_model=DispatchPlanResponse)
        def plan_dispatch(
            payload: DispatchRunRequest | None = None,
            session: Session = Depends(session_dep),
        ) -> DispatchPlanResponse:
            body = payload or DispatchRunRequest()
            mode = body.mode or body.strategy or get_settings().dispatch_default_mode
            canonical, assignments, notes = self._service(session).plan_pending(mode)
            return DispatchPlanResponse(
                mode=canonical,
                assignments=[self._assignment_out(a) for a in assignments],
                notes=list(notes),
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
            if result.applied and result.assigned:
                self._database.last_applied_dispatch_mode = result.strategy
            return self._to_response(result)

    def run_dispatch(
        self,
        session: Session,
        strategy: str,
        *,
        apply: bool = True,
    ) -> DispatchRunResponse:
        result = self._service(session).run(strategy, apply=apply)
        if result.applied and result.assigned:
            self._database.last_applied_dispatch_mode = result.strategy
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
        )
