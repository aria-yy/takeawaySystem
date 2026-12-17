"""订单 REST。"""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import DatabaseManager
from app.models.enums import OrderStatus
from app.schemas.order import OrderCreate, OrderRead, OrderUpdate
from app.services.order_service import DuplicateOrderNoError, OrderService


class AcceptOrderRequest(BaseModel):
    estimated_prep_minutes: int = Field(ge=1, le=60)


class OrderRouter:
    def __init__(self, database: DatabaseManager) -> None:
        self._database = database
        self.router = APIRouter(prefix="/orders", tags=["orders"])
        self._register_routes()

    def _session(self) -> Callable[[], Generator[Session, None, None]]:
        def get_session() -> Generator[Session, None, None]:
            yield from self._database.session()

        return get_session

    def _register_routes(self) -> None:
        session_dep = self._session()

        @self.router.get("", response_model=list[OrderRead])
        def list_orders(
            status_filter: Optional[OrderStatus] = None,
            merchant_id: Optional[int] = None,
            session: Session = Depends(session_dep),
        ) -> list[OrderRead]:
            return self.list_orders(session, status_filter, merchant_id)

        @self.router.post(
            "",
            response_model=OrderRead,
            status_code=status.HTTP_201_CREATED,
        )
        def create_order(
            payload: OrderCreate,
            session: Session = Depends(session_dep),
        ) -> OrderRead:
            return self.create_order(session, payload)

        @self.router.get("/{order_id}", response_model=OrderRead)
        def get_order(
            order_id: int,
            session: Session = Depends(session_dep),
        ) -> OrderRead:
            return self.get_order(session, order_id)

        @self.router.patch("/{order_id}", response_model=OrderRead)
        def update_order(
            order_id: int,
            payload: OrderUpdate,
            session: Session = Depends(session_dep),
        ) -> OrderRead:
            return self.update_order(session, order_id, payload)

        @self.router.post("/{order_id}/accept", response_model=OrderRead)
        def accept_order(
            order_id: int,
            payload: AcceptOrderRequest,
            session: Session = Depends(session_dep),
        ) -> OrderRead:
            return self.accept_order(session, order_id, payload.estimated_prep_minutes)

    def list_orders(
        self,
        session: Session,
        status_filter: Optional[OrderStatus] = None,
        merchant_id: Optional[int] = None,
    ) -> list[OrderRead]:
        service = OrderService(session)
        return [
            OrderService.to_read(o)
            for o in service.list_orders(status_filter, merchant_id)
        ]

    def create_order(self, session: Session, payload: OrderCreate) -> OrderRead:
        service = OrderService(session)
        try:
            order = service.create_order(payload)
        except DuplicateOrderNoError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc
        return OrderService.to_read(order)

    def get_order(self, session: Session, order_id: int) -> OrderRead:
        service = OrderService(session)
        order = service.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="订单不存在")
        return OrderService.to_read(order)

    def update_order(
        self,
        session: Session,
        order_id: int,
        payload: OrderUpdate,
    ) -> OrderRead:
        service = OrderService(session)
        order = service.update_order(order_id, payload)
        if order is None:
            raise HTTPException(status_code=404, detail="订单不存在")
        return OrderService.to_read(order)

    def accept_order(
        self,
        session: Session,
        order_id: int,
        prep_minutes: int,
    ) -> OrderRead:
        service = OrderService(session)
        try:
            order = service.accept_order(order_id, prep_minutes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if order is None:
            raise HTTPException(status_code=404, detail="订单不存在")
        return OrderService.to_read(order)
