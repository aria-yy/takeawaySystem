"""商家服务：最小 CRUD 骨架。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.merchant import Merchant
from app.schemas.merchant import MerchantCreate


class MerchantService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_merchants(self) -> list[Merchant]:
        return list(self._session.scalars(select(Merchant).order_by(Merchant.id)).all())

    def get_merchant(self, merchant_id: int) -> Merchant | None:
        return self._session.get(Merchant, merchant_id)

    def create_merchant(self, payload: MerchantCreate) -> Merchant:
        merchant = Merchant(
            name=payload.name,
            address=payload.address,
            grid_x=payload.grid_x,
            grid_y=payload.grid_y,
        )
        self._session.add(merchant)
        self._session.commit()
        self._session.refresh(merchant)
        return merchant
