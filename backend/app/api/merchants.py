"""商家 REST：位置与出餐 ETA。"""

from __future__ import annotations

from collections.abc import Callable, Generator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.schemas.merchant import MerchantCreate, MerchantRead, MerchantUpdate
from app.services.merchant_service import MerchantService


class MerchantRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/merchants", tags=["merchants"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.get("", response_model=list[MerchantRead])
        def list_merchants(
            session: Session = Depends(session_dep),
        ) -> list[MerchantRead]:
            return self.list_merchants(session)

        @self.router.post(
            "",
            response_model=MerchantRead,
            status_code=status.HTTP_201_CREATED,
        )
        def create_merchant(
            payload: MerchantCreate,
            session: Session = Depends(session_dep),
        ) -> MerchantRead:
            return self.create_merchant(session, payload)

        @self.router.get("/{merchant_id}", response_model=MerchantRead)
        def get_merchant(
            merchant_id: int,
            session: Session = Depends(session_dep),
        ) -> MerchantRead:
            return self.get_merchant(session, merchant_id)

        @self.router.patch("/{merchant_id}", response_model=MerchantRead)
        def update_merchant(
            merchant_id: int,
            payload: MerchantUpdate,
            session: Session = Depends(session_dep),
        ) -> MerchantRead:
            return self.update_merchant(session, merchant_id, payload)

    def list_merchants(self, session: Session) -> list[MerchantRead]:
        service = MerchantService(session)
        return [MerchantRead.model_validate(m) for m in service.list_merchants()]

    def create_merchant(
        self,
        session: Session,
        payload: MerchantCreate,
    ) -> MerchantRead:
        service = MerchantService(session)
        return MerchantRead.model_validate(service.create_merchant(payload))

    def get_merchant(self, session: Session, merchant_id: int) -> MerchantRead:
        service = MerchantService(session)
        merchant = service.get_merchant(merchant_id)
        if merchant is None:
            raise HTTPException(status_code=404, detail="商家不存在")
        return MerchantRead.model_validate(merchant)

    def update_merchant(
        self,
        session: Session,
        merchant_id: int,
        payload: MerchantUpdate,
    ) -> MerchantRead:
        service = MerchantService(session)
        merchant = service.update_merchant(merchant_id, payload)
        if merchant is None:
            raise HTTPException(status_code=404, detail="商家不存在")
        return MerchantRead.model_validate(merchant)
