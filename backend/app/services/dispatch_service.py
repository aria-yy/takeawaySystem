"""调度服务占位：后续接入规则保底 / 遗传算法。"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session


@dataclass(frozen=True)
class DispatchPlaceholderResult:
    message: str
    strategy: str
    assigned: int


class DispatchService:
    """骨架阶段仅返回占位响应，不做真实派单。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def run_placeholder(self, strategy: str = "rules_fallback") -> DispatchPlaceholderResult:
        _ = self._session  # 预留：后续从此会话读取待派池与骑手状态
        return DispatchPlaceholderResult(
            message="调度引擎尚未实现；当前为骨架占位。",
            strategy=strategy,
            assigned=0,
        )
