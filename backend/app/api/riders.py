"""骑手 REST：位置/状态与在手订单。"""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.schemas.order import OrderRead
from app.schemas.rider import RiderCreate, RiderRead, RiderUpdate
from app.services.rider_service import RiderService


class RiderUpdateRequest(RiderUpdate):
    auto_dispatch: Optional[bool] = Field(
        default=None,
        description="覆盖全局 AUTO_DISPATCH；状态/位置变更时可触发重规划",
    )


class RiderUpdateResponse(RiderRead):
    dispatch_assigned: int = 0
    dispatch_notes: list[str] = Field(default_factory=list)


class RiderRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/riders", tags=["riders"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.get("", response_model=list[RiderRead])
        def list_riders(session: Session = Depends(session_dep)) -> list[RiderRead]:
            return self.list_riders(session)

        @self.router.post(
            "",
            response_model=RiderRead,
            status_code=status.HTTP_201_CREATED,
        )
        def create_rider(
            payload: RiderCreate,
            session: Session = Depends(session_dep),
        ) -> RiderRead:
            return self.create_rider(session, payload)

        @self.router.get("/{rider_id}", response_model=RiderRead)
        def get_rider(
            rider_id: int,
            session: Session = Depends(session_dep),
        ) -> RiderRead:
            return self.get_rider(session, rider_id)

        @self.router.patch("/{rider_id}", response_model=RiderUpdateResponse)
        def update_rider(
            rider_id: int,
            payload: RiderUpdateRequest,
            session: Session = Depends(session_dep),
        ) -> RiderUpdateResponse:
            return self.update_rider(session, rider_id, payload)

        @self.router.get("/{rider_id}/active-orders", response_model=list[OrderRead])
        def active_orders(
            rider_id: int,
            session: Session = Depends(session_dep),
        ) -> list[OrderRead]:
            return self.active_orders(session, rider_id)

    def list_riders(self, session: Session) -> list[RiderRead]:
        service = RiderService(session)
        riders = service.list_riders()
        counts = service.active_order_counts([r.id for r in riders])
        positions = service.live_positions(riders)
        return [
            service.to_read(r, counts.get(r.id, 0), positions.get(r.id))
            for r in riders
        ]

    def create_rider(self, session: Session, payload: RiderCreate) -> RiderRead:
        service = RiderService(session)
        rider = service.create_rider(payload)
        return service.to_read(rider, 0)

    def get_rider(self, session: Session, rider_id: int) -> RiderRead:
        service = RiderService(session)
        rider = service.get_rider(rider_id)
        if rider is None:
            raise HTTPException(status_code=404, detail="骑手不存在")
        return service.to_read(rider)

    def update_rider(
        self,
        session: Session,
        rider_id: int,
        payload: RiderUpdateRequest,
    ) -> RiderUpdateResponse:
        service = RiderService(session)
        update = RiderUpdate.model_validate(
            payload.model_dump(exclude={"auto_dispatch"}, exclude_unset=True)
        )
        rider, dispatch = service.update_rider(
            rider_id,
            update,
            auto_dispatch=payload.auto_dispatch,
        )
        if rider is None:
            raise HTTPException(status_code=404, detail="骑手不存在")
        base = service.to_read(rider)
        return RiderUpdateResponse(
            **base.model_dump(),
            dispatch_assigned=dispatch.assigned if dispatch else 0,
            dispatch_notes=list(dispatch.notes) if dispatch else [],
        )

    def active_orders(self, session: Session, rider_id: int) -> list[OrderRead]:
        service = RiderService(session)
        if service.get_rider(rider_id) is None:
            raise HTTPException(status_code=404, detail="骑手不存在")
        return RiderService.orders_to_read(service.active_orders(rider_id))
