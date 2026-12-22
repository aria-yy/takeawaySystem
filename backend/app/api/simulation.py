"""仿真 REST：网格地图 / 场景种子 / 订单生成 / 实体放置。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.schemas.merchant import MerchantRead
from app.schemas.rider import RiderRead
from app.schemas.simulation import (
    GenerateOrdersRequest,
    GenerateOrdersResponse,
    GeoFrameRead,
    PlaceEntitiesRequest,
    PlaceEntitiesResponse,
    SeedScenarioRequest,
    SeedScenarioResponse,
    SimulationStatusRead,
)
from app.simulation.service import SimulationService


class SimulationRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/simulation", tags=["simulation"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.get("/map", response_model=GeoFrameRead)
        def get_map(session: Session = Depends(session_dep)) -> GeoFrameRead:
            return self.get_map(session)

        @self.router.get("/status", response_model=SimulationStatusRead)
        def get_status(session: Session = Depends(session_dep)) -> SimulationStatusRead:
            return self.get_status(session)

        @self.router.post("/seed", response_model=SeedScenarioResponse)
        def seed_scenario(
            payload: SeedScenarioRequest,
            session: Session = Depends(session_dep),
        ) -> SeedScenarioResponse:
            return self.seed_scenario(session, payload)

        @self.router.post("/orders/generate", response_model=GenerateOrdersResponse)
        def generate_orders(
            payload: GenerateOrdersRequest,
            session: Session = Depends(session_dep),
        ) -> GenerateOrdersResponse:
            return self.generate_orders(session, payload)

        @self.router.post("/place", response_model=PlaceEntitiesResponse)
        def place_entities(
            payload: PlaceEntitiesRequest,
            session: Session = Depends(session_dep),
        ) -> PlaceEntitiesResponse:
            return self.place_entities(session, payload)

    def _remember_seed(self, seed: int | None) -> None:
        if seed is not None:
            self._database.last_simulation_seed = int(seed)

    def _status_payload(
        self,
        session: Session,
        seed: int | None = None,
    ) -> SimulationStatusRead:
        effective = (
            seed
            if seed is not None
            else self._database.last_simulation_seed
        )
        snap = SimulationService(session).status(seed=effective)
        return SimulationStatusRead(
            seed=snap.seed,
            map=GeoFrameRead(**snap.map),
            merchant_count=snap.merchant_count,
            rider_count=snap.rider_count,
            order_count=snap.order_count,
            pending_accept=snap.pending_accept,
            pending_dispatch=snap.pending_dispatch,
            delivering=snap.delivering,
        )

    def get_map(self, session: Session) -> GeoFrameRead:
        data = SimulationService(session).get_map()
        return GeoFrameRead(**data)

    def get_status(self, session: Session) -> SimulationStatusRead:
        return self._status_payload(session)

    def seed_scenario(
        self,
        session: Session,
        payload: SeedScenarioRequest,
    ) -> SeedScenarioResponse:
        service = SimulationService(session)
        try:
            result = service.seed_scenario(
                seed=payload.seed,
                merchant_count=payload.merchant_count,
                rider_count=payload.rider_count,
                order_count=payload.order_count,
                clear_existing=payload.clear_existing,
                use_catalog_anchors=payload.use_catalog_anchors,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        self._remember_seed(result.seed)
        return SeedScenarioResponse(
            seed=result.seed,
            cleared=result.cleared,
            merchants=[MerchantRead.model_validate(m) for m in result.merchants],
            riders=[RiderRead.model_validate(r) for r in result.riders],
            orders=service.orders_as_read(result.orders),
            status=self._status_payload(session, seed=result.seed),
        )

    def generate_orders(
        self,
        session: Session,
        payload: GenerateOrdersRequest,
    ) -> GenerateOrdersResponse:
        service = SimulationService(session)
        try:
            result = service.generate_orders(
                seed=payload.seed,
                count=payload.count,
                merchant_ids=payload.merchant_ids,
                clear_orders=payload.clear_orders,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        self._remember_seed(result.seed)
        return GenerateOrdersResponse(
            seed=result.seed,
            created=len(result.orders),
            orders=service.orders_as_read(result.orders),
            status=self._status_payload(session, seed=result.seed),
        )

    def place_entities(
        self,
        session: Session,
        payload: PlaceEntitiesRequest,
    ) -> PlaceEntitiesResponse:
        if payload.merchants is None and payload.riders is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请至少提供 merchants 或 riders",
            )
        service = SimulationService(session)
        try:
            result = service.place_entities(
                seed=payload.seed,
                merchants=(
                    [m.model_dump(exclude_unset=True) for m in payload.merchants]
                    if payload.merchants is not None
                    else None
                ),
                riders=(
                    [r.model_dump(exclude_unset=True) for r in payload.riders]
                    if payload.riders is not None
                    else None
                ),
                replace=payload.replace,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        self._remember_seed(payload.seed)
        return PlaceEntitiesResponse(
            merchants=[MerchantRead.model_validate(m) for m in result.merchants],
            riders=[RiderRead.model_validate(r) for r in result.riders],
            status=self._status_payload(session, seed=payload.seed),
        )
