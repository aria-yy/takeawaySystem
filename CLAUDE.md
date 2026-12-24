# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

外卖骑手智能调度系统（软件工程课程大作业）。核心叙事：将「骑手分配 + 取送顺序」整体建模为 **PDPTW**（带时间窗取送货问题，NP-Hard），用**遗传算法（Memetic：GA + 2-opt 局部搜索）**近似求解（主类：搜索型），并以 **≥3 决策分支的规则调度**作保底与对照。优化目标：`超时单数 × 大权重 + 总配送时长`。

地理场景：**深圳福田真实坐标（GCJ-02，华强北—福田CBD—上下沙）**，距离统一走 `app/dispatch/geo.py` 的 `DistanceProvider`（Haversine × 1.35 道路系数，纯本地、智能体依赖自包含）；前端 API 模式渲染高德地图（无 Key 自动降级网格示意），本地仿真模式仍用 1000×800 网格。

## 常用命令

### 后端（FastAPI，需先起 PostgreSQL）

```bash
docker compose up -d db                      # 只起数据库
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000    # 空库启动自动灌江湾区演示种子
pytest -q                                    # 全部测试
pytest tests/test_ga_dispatch_unit.py -q     # 单个测试文件
pytest tests/test_ga_dispatch_unit.py::test_name -q  # 单个测试
```

### 前端（Node 22+，React 19 + Vite + Meta Astryx）

```bash
cd frontend
npm ci
npm run dev          # 打开 http://localhost:5173/takeaway/（base 是 /takeaway/，不是根路径）
npm run lint         # oxlint
npm run build        # tsc -b && vite build
npm run astryx -- doctor --built src   # 交付 UI 改动前必跑，失败不得交付
```

### 一键联调 / 重置

```bash
docker compose up --build -d     # db + api；API 在 :8000，OpenAPI 在 /docs
docker compose down -v           # 表结构变更后旧卷冲突时用（清库重灌种子）
python -m scripts.seed_simulation --seed 42 --orders 12   # backend/ 下，可复现仿真种子
```

## 架构

### 后端分层（纯面向对象约束，课程要求类封装）

`TakeawayApplication`（`app/application.py`）组装 `AppSettings` + `DatabaseManager` + 各 Router，是唯一入口（`app.main:app`）。分层为 `api/`（路由类）→ `services/`（业务）→ `models/`（SQLAlchemy ORM）+ `schemas/`（Pydantic）。lifespan 中建表并调 `SeedService.ensure_demo_data()`。

### 调度引擎（核心，可插拔策略）

- 统一契约：`DispatchService.plan(orders, riders, merchants, *, mode="rules"|"ga"|"greedy", now) -> list[Assignment]`。
- 所有规划器继承 `app/dispatch/base.py` 的 `DispatchPlanner` ABC；输入输出是 `app/dispatch/types.py` 的**纯 dataclass 快照**（`PlanOrder`/`PlanRider`/`PlanMerchant`/`RouteStop`），与 ORM 解耦——新策略不要直接吃 ORM 对象。
- 距离只经 `app/dispatch/geo.py` 的 `DistanceProvider`（默认 `HaversineDistanceProvider`，米）；任何策略不要手写 `math.hypot` 算经纬度。
- **路线双层设计**：决策层（GA/rules/greedy 适应度）用自包含 Haversine；展示层由 `app/services/route_service.py` 的 `AMapRouteService` 在派单写回（`apply_assignments`）时调高德路径规划生成真实路网路线写入 `order.route_points`，真实路程/耗时落 `real_distance_km`/`real_duration_minutes`，汇总随 `agent_stats.real_routes` 透出（TTL 缓存 30 分钟；接口链电动车优先→骑行兜底；无 Key/失败自动降级直线；`POST /api/dispatch/refresh-routes` 幂等补齐存量）。后端需「Web服务」类型 Key（`AMAP_REST_KEY`），与前端 JS Key 不同、不能混用。
- **实时路况感知**：每次规划前拉高德交通态势（v3 rectangle 对角线有限长 → 福田 3×2 瓦片分片查询，evaluation 为百分比字符串），折算路况系数（缓行×0.4、严重拥堵×1.4）并注入：GA 速度模型除以系数（决策保守化）、真实耗时与 ETA 乘以系数（超时率随路况波动）、`agent_stats.real_routes.traffic_factor` 透出。系数查询 90s 缓存，失败回退 1.0。
- `rules.py` 规则保底（urgent / batch_merchant / nearest 就近+负载上限 ≥3 分支）；`greedy.py` 贪心基线；`app/dispatch/ga/` Memetic 遗传求解器（`GeneticPDPTWSolver` + `RouteLocalSearch` 2-opt 精修），超参在 `ga/config.py` 的 `GeneticConfig`（overtime_weight=10000 远大于时长权重；速度 350 m/min；time_budget_ms=2000 限延迟）。`solve_detailed()` 返回收敛统计 `GAPlanResult`，经 `DispatchPlanResponse.agent_stats` 暴露给前端。
- **批次派单（美团式）**：接单只进待派池，仿真时钟（10s）在批次窗口期满（`dispatch_batch_window_seconds=60`，或积压 ≥ `dispatch_batch_max_pending=10` 单）时一次性批量派单——遗传调度一次优化一整批；GA 模式下用上次派单结果热启动（`DispatchService._warm_cache`）。配送状态由同一时钟按骑手实时位置地理围栏自动推进（到店 ≤60m 取餐、到顾客 ≤10m 送达）。

### 坐标系约定（跨端一致，改动前必读）

**API 模式 = GCJ-02 经纬度**：ORM 列 `merchant/rider.lng|lat`、`order.pickup_lng|lat`、`dropoff_lng|lat`，`route_points` 为 `[lng, lat]` 折线；范围在深圳福田（`app/simulation/geo.py` 的 `FUTIAN_FRAME`，华强北—福田CBD—上下沙）。前端仅在「网格降级/本地仿真」时用 `frontend/src/geo.ts` 的 `lngLatToAtlas` 线性投影回 1000×800 atlas。`app/simulation/grid.py` 的 GridMap 仅保留给本地仿真降级与测试。种子目录 `simulation/catalog.py` 为深圳真实地标，按 seed 可复现。

### 前端

- API 客户端类 `TakeawayApiClient` 封装在 `frontend/src/api/`；页面组件在 `src/`（DispatchMap 首屏、PlaceOrder、MerchantDesk、RiderDesk、ExperimentDesk、MetricsStrip）。
- 顶栏可在 **API**（真实后端，Vite 代理 `/api`、`/health` → `localhost:8000`，调度地图约 5s 短轮询，AMap 真实地图渲染）与**仿真**（纯本地 `src/scenario.ts` 网格样例）间切换。
- 高德 Key 配置：`frontend/.env.local` 的 `VITE_AMAP_KEY` / `VITE_AMAP_SECURITY_CODE`（模板见 `.env.example`）；未配置或加载失败自动降级网格示意（路演离线兜底）。
- 部署约定：静态资源挂在 `/takeaway/` 子路径，API 在站点根 `/api`、`/health`；根路径构建用 `VITE_BASE=/ npm run build`。

### Astryx UI 约束（frontend/AGENTS.md，违反会导致组件无样式）

- 页面从模板起步（`npm run astryx -- build "<idea>"` → `template <name> <path>`），不在空白上手写。
- **禁止裸 `<div>`/`<span>`**——布局与间距一律用 Astryx 组件；props 传文本用 `label`，布尔以 `is`/`has` 开头。
- 样式只用组件 props 和设计 token（`var(--color-*|--spacing-*|--radius-*)`），**禁止裸 hex/px**；主题级改动走 theme，不改单页 gap/padding。
- 用组件前先 `astryx component <Name>` 看 props；交付前 `astryx doctor --built src` 必须通过。

## 关键文档

- `docs/project-context.md` — 技术选型与考核叙事（纯 OOP 约束的出处）
- `docs/agent-explanation.md` — 智能体考核口径（GA+PDPTW 主 / 规则保底）
- `docs/feature-modules.md`、`docs/ui-style-guide.md` — 功能清单与界面规范
- `backend/README.md` — 调度 REST 接口全表（`/api/dispatch/*`、`/api/orders/{id}/accept|pickup|complete|cancel` 等）
