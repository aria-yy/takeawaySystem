# 项目上下文

- **名称**：外卖订单系统（蜂驰 · 骑手智能调度）
- **本机工作根目录**：`D:\takeaway_system`（文档、代码与产出的权威落盘路径）
- **Library（Agent Store）**：云端**协作副本**；与本机交付冲突时，以 `D:\takeaway_system` 为准

## 技术选型（用户已定 · 2026-12-15）

| 项 | 选定 |
|---|---|
| 后端 | **Python** |
| 设计约束 | **必须纯面向对象（类封装）**，调度引擎与业务实体以类承载 |
| 数据库 | **PostgreSQL** |

前端 UI：**React 19+ + Meta Astryx**；主题待确认（首屏可切换 Butter / Matcha / Y2K / Stone，默认演示 Butter；见 [UI 风格与规范](ui-style-guide.md)、`frontend/`）。部署方式等未锁定项保持待定。

## 智能体主叙事（考核）

- **主类**：搜索型 — 遗传算法求解 PDPTW（NP-Hard）
- **保底**：规则型 ≥3 决策分支
- 说明文档：[智能体说明](agent-explanation.md)

## 已有资料（Library 副本）

- [功能模块清单](feature-modules.md)
- [智能体说明](agent-explanation.md)
- [Astryx 使用指南](astryx-usage.md)
- [UI 风格与规范](ui-style-guide.md)（主题待确认：Butter / Matcha / Y2K / Stone）
- 上传：`uploads/选题立项书.md`
