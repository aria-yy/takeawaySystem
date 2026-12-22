# 实验报告 16 章写作骨架（纲要要求⑤ + 交付清单 b）

纲要规定报告 PDF ≤40 页、含目录共 16 章。本文件把每章要求映射到仓库已有素材，写作时直接取用；打 ★ 的是评分权重高的核心章节。

| 章 | 纲要要求 | 素材出处 |
|---|---|---|
| 1 | 面向对象基本概念 | `docs/project-context.md`（纯 OOP 约束出处）；分层 api/services/models 即封装/继承/多态实例 |
| 2 | 面向对象编程语言基础 | Python + FastAPI + SQLAlchemy；`backend/app/dispatch/base.py` ABC 抽象类示例 |
| 3 | 开发工具与项目管理 | Git 仓库、分支流（stream A/B/C/D PR）、Docker Compose、pytest、oxlint |
| 4 ★ | 需求分析 | `docs/feature-modules.md`（功能清单）；角色：顾客/商家/骑手/调度员 |
| 5 | UML 系统建模 | `docs/uml-modeling.md` + `docs/uml/*.puml`（用例图、类图、顺序图各一，缺一不可） |
| 6 | 数据库设计 | `backend/app/models/`（Order/Merchant/Rider + enums）；PostgreSQL；docker compose 卷 |
| 7 ★ | 核心类与软件构架设计 | `docs/project-context.md` 架构节；`TakeawayApplication` 组装入口；`DispatchService.plan` 统一契约 |
| 8 | 界面设计与实现 | `docs/ui-style-guide.md`；`frontend/src/` 六大页面组件；Astryx 设计 token |
| 9 | 主程序设计与实现 | `backend/app/application.py` + `app/main.py` lifespan 建表/灌种子 |
| 10 | 功能实现列表 | `docs/feature-modules.md`；**智能体功能必须单独成行**：GA 求解 PDPTW + ≥3 分支规则调度 |
| 11 | 软件测试与优化 | `backend/tests/` 8 个测试文件（含 GA 单测）；智能体决策正确性验证 = `test_ga_dispatch_unit.py` + 策略对比实验 `ExperimentDesk` |
| 12 | 软件部署与发布 | 一键启动 `docker compose up --build -d`（db+api+frontend）；`deploy/nginx*.conf.example` |
| 13 | 项目总结与经验分享 | 多流并行开发、可插拔策略解耦、坐标系三处同步等经验 |
| 14 | 课程回顾与拓展学习 | 结合真实地图 API 规划方向（见 CLAUDE.md） |
| 15 | 参考文献 | PDPTW、遗传算法、FastAPI/SQLAlchemy 官方文档等 |
| 16 | **智能体设计专章** | `docs/agent-explanation.md` 为主素材，按下表展开 |

## 第 16 章子节映射

| 子节 | 内容与素材 |
|---|---|
| 16.1 类型与目标 | 搜索型为主（遗传算法解 NP-Hard PDPTW）+ 规则型保底对照（满足及格线 b 与 a 双达标） |
| 16.2 环境-感知-决策-执行循环 | `dispatch_service.py`：DB 快照（感知）→ plan（决策）→ 写回 Assignment（执行）；AUTO_DISPATCH 钩子在商家接单/骑手变更/送达时自动 replan（顺序图见 `docs/uml/sequence-dispatch.puml`）；决策距离统一经 `DistanceProvider`（Haversine，自包含无外部 API） |
| 16.3 知识表示与数据结构 | 纯 dataclass 快照 `PlanOrder/PlanRider/PlanMerchant/RouteStop`；Chromosome 编码（取送顺序+骑手分配） |
| 16.4 算法选型与流程 | `app/dispatch/ga/`（solver/chromosome/evaluator/operators/local_search/config）；**Memetic：GA + 2-opt/relocation 局部搜索**；适应度 = 超时单×10000 + 总配送时长；时间预算（time_budget_ms）/最大评估次数；上一次解热启动；停滞自适应变异率 |
| 16.5 与 OO 系统接口设计（序列图） | `DispatchService.plan(mode="rules"|"ga"|"greedy")` 统一契约 + 第 5 章顺序图；`agent_stats` 字段把收敛统计暴露给前端 |
| 16.6 性能评估 | `python -m scripts.benchmark_dispatch` 产出三策略对比表（`docs/benchmark-latest.md`：GA 超时 0.12 vs 规则 1.88 vs 贪心 4.50）+ ExperimentDesk / `agent_stats` 收敛曲线；**实时路况系数标定**（缓行×0.4、严重拥堵×1.4 的经验权重，福田 6 瓦片平均，见 `route_service._parse_traffic_factor`）与模型 ETA vs 高德真实耗时对比 |
| 16.7 伦理与风险 | 骑手劳动强度（超时惩罚权重权衡）、仿真数据与真实地图差异、隐私（位置上报） |

## 其余交付物（非代码，按清单 c/d/f 由团队完成）

- c) 团队汇报 PPT 10~13 张、≤7 min，每位成员上台；
- d) 演示视频 ≤3 min，**必须含智能体决策录屏**（建议录 DispatchMap 上触发 GA 派单 + ExperimentDesk 对比）；
- f) 团队贡献量 Excel，**智能体模块占比单独列出**。
