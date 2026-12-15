"""骑手服务：最小 CRUD 骨架。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.rider import Rider
from app.schemas.rider import RiderCreate, RiderUpdate


class RiderService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_riders(self) -> list[Rider]:
        return list(self._session.scalars(select(Rider).order_by(Rider.id)).all())

    def get_rider(self, rider_id: int) -> Rider | None:
        return self._session.get(Rider, rider_id)

    def create_rider(self, payload: RiderCreate) -> Rider:
        rider = Rider(
            name=payload.name,
            status=payload.status,
            grid_x=payload.grid_x,
            grid_y=payload.grid_y,
        )
        self._session.add(rider)
        self._session.commit()
        self._session.refresh(rider)
        return rider

    def update_rider(self, rider_id: int, payload: RiderUpdate) -> Rider | None:
        rider = self.get_rider(rider_id)
        if rider is None:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(rider, key, value)
        self._session.commit()
        self._session.refresh(rider)
        return rider
