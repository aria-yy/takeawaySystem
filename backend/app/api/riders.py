"""骑手 REST 骨架。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.schemas.rider import RiderCreate, RiderRead, RiderUpdate
from app.services.rider_service import RiderService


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

        @self.router.patch("/{rider_id}", response_model=RiderRead)
        def update_rider(
            rider_id: int,
            payload: RiderUpdate,
            session: Session = Depends(session_dep),
        ) -> RiderRead:
            return self.update_rider(session, rider_id, payload)

    def list_riders(self, session: Session) -> list[RiderRead]:
        service = RiderService(session)
        return [RiderRead.model_validate(r) for r in service.list_riders()]

    def create_rider(self, session: Session, payload: RiderCreate) -> RiderRead:
        service = RiderService(session)
        return RiderRead.model_validate(service.create_rider(payload))

    def get_rider(self, session: Session, rider_id: int) -> RiderRead:
        service = RiderService(session)
        rider = service.get_rider(rider_id)
        if rider is None:
            raise HTTPException(status_code=404, detail="骑手不存在")
        return RiderRead.model_validate(rider)

    def update_rider(
        self,
        session: Session,
        rider_id: int,
        payload: RiderUpdate,
    ) -> RiderRead:
        service = RiderService(session)
        rider = service.update_rider(rider_id, payload)
        if rider is None:
            raise HTTPException(status_code=404, detail="骑手不存在")
        return RiderRead.model_validate(rider)
