"""健康检查路由（类封装）。"""

from __future__ import annotations

from fastapi import APIRouter

from app.config import AppSettings
from app.schemas.common import HealthResponse


class HealthRouter:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings
        self.router = APIRouter(tags=["health"])
        self.router.add_api_route(
            "/health",
            self.health,
            methods=["GET"],
            response_model=HealthResponse,
        )

    def health(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self._settings.app_name,
            version=self._settings.app_version,
        )
