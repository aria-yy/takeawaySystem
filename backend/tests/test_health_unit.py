"""不依赖数据库的健康检查冒烟。"""

from __future__ import annotations

from app.config import AppSettings
from app.api.health import HealthRouter


def test_health_payload() -> None:
    settings = AppSettings(app_name="Takeaway API", app_version="0.1.0", amap_rest_key="")
    body = HealthRouter(settings).health()
    assert body.status == "ok"
    assert body.service == "Takeaway API"
    assert body.version == "0.1.0"
