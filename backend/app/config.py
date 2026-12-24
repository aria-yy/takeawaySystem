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
    # 美团式批次派单窗口：接单后订单在待派池积压至窗口期满，
    # 由仿真时钟一次性批量派单（攒批让遗传调度一次优化一整批）
    dispatch_batch_window_seconds: int = 60
    dispatch_batch_max_pending: int = 10

    # 地理坐标（GCJ-02）仿真配置
    map_provider: str = "amap"
    haversine_road_factor: float = 1.35

    # 高德 Web 服务路径规划（展示层；Key 类型须为「Web服务」，与前端 JS Key 不同）
    # 默认 v4 骑行路径规划（个人开发者可用）；未配置 Key 时路线降级为直线
    amap_rest_key: str = ""
    amap_direction_url: str = "https://restapi.amap.com/v4/direction/bicycling"
    amap_route_cache_seconds: int = 1800


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
