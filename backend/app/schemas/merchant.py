"""商家 Schema。"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class MerchantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    address: str = ""
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None


class MerchantRead(ORMModel):
    id: int
    name: str
    address: str
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None
