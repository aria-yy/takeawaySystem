"""商家服务：位置与出餐 ETA。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.merchant import Merchant
from app.schemas.merchant import MerchantCreate, MerchantUpdate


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
            typical_prep_minutes=payload.typical_prep_minutes,
        )
        self._session.add(merchant)
        self._session.commit()
        self._session.refresh(merchant)
        return merchant

    def update_merchant(
        self,
        merchant_id: int,
        payload: MerchantUpdate,
    ) -> Merchant | None:
        merchant = self.get_merchant(merchant_id)
        if merchant is None:
            return None
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(merchant, key, value)
        self._session.commit()
        self._session.refresh(merchant)
        return merchant
