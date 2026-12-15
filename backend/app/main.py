"""Uvicorn 入口：`uvicorn app.main:app`。"""

from __future__ import annotations

from app.application import TakeawayApplication

app = TakeawayApplication().create()
