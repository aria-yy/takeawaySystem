"""应用配置：以类封装环境变量与默认值。"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """从环境变量 / `.env` 加载运行时配置。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Takeaway API"
    app_version: str = "0.1.0"
    debug: bool = False
    api_prefix: str = "/api"

    database_url: str = (
        "postgresql+psycopg://takeaway:takeaway@localhost:5432/takeaway"
    )
    database_echo: bool = False

    # Auto-assign when an order enters the pending pool or a rider state changes.
    auto_dispatch: bool = True
    dispatch_default_mode: str = "rules"
    dispatch_urgent_within_minutes: int = 20


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
