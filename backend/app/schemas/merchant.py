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
    typical_prep_minutes: Optional[int] = Field(default=None, ge=1, le=60)


class MerchantUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    address: Optional[str] = None
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None
    typical_prep_minutes: Optional[int] = Field(default=None, ge=1, le=60)


class MerchantRead(ORMModel):
    id: int
    name: str
    address: str
    grid_x: Optional[float] = None
    grid_y: Optional[float] = None
    typical_prep_minutes: Optional[int] = None
