# 项目上下文

- **名称**：Takeaway · 外卖骑手智能调度系统
- **本机工作根目录**：`D:\takeaway_system`（文档、代码与产出的权威落盘路径）
- **Library（Agent Store）**：云端**协作副本**；与本机交付冲突时，以 `D:\takeaway_system` 为准

## 技术选型（用户已定 · 2026-12-15）

| 项 | 选定 |
|---|---|
| 后端 | **Python** |
| 设计约束 | **必须纯面向对象（类封装）**，调度引擎与业务实体以类承载 |
| 数据库 | **PostgreSQL** |

前端 UI：**React 19+ + Meta Astryx**；`frontend/` 以调度地图为首屏，并包含下单、商家、骑手任务和实验对照。数据为本地仿真样例。

## 智能体主叙事（考核）

- **主类**：搜索型 — 遗传算法求解 PDPTW（NP-Hard）
- **保底**：规则型 ≥3 决策分支
- 说明文档：[智能体说明](agent-explanation.md)

## 已有资料（Library 副本）

- [功能模块清单](feature-modules.md)
- [智能体说明](agent-explanation.md)
- [Astryx 使用指南](astryx-usage.md)
- [UI 风格与规范](ui-style-guide.md)
- 上传：`uploads/选题立项书.md`
