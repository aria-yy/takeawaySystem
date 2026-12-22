# Takeaway · 外卖骑手智能调度

权威本机路径意向：`D:\takeaway_system`。

## 文档

- [项目上下文](docs/project-context.md)
- [功能模块清单](docs/feature-modules.md)
- [调度工作台界面规范](docs/ui-style-guide.md)
- [Astryx 使用指南](docs/astryx-usage.md)
- [UML 系统建模（用例图/类图/顺序图）](docs/uml-modeling.md)
- [实验报告 16 章写作骨架](docs/report-outline.md)
- [调度策略性能对比](docs/benchmark-latest.md)

## 仓库结构

```
takeawaySystem/
  frontend/          # React + Vite + Astryx
  backend/           # FastAPI OOP + SQLAlchemy
  docker-compose.yml # postgres + api + frontend（一键启动）
  deploy/            # 生产 Nginx 示例（可选）
  docs/
```

## 快速联调（Docker Compose + Vite）

1. 一键启动数据库、API 与前端（纲要要求⑥：一键启动）：

```bash
docker compose up --build -d
```

- API：`http://localhost:8000`
- 前端：`http://localhost:5173/takeaway/`（compose 内 `frontend` 服务，Nginx 托管构建产物并反代 `/api`、`/health`）
- 健康检查：`GET /health`
- OpenAPI：`http://localhost:8000/docs`
- PostgreSQL：`localhost:5432`（用户/库/密码均为 `takeaway`）
- 首次启动会写入江湾区演示商家、骑手与订单种子数据

2. （可选，前端热更新开发模式）另开终端启动 Vite：

```bash
cd frontend
npm ci
npm run dev
```

3. 浏览器打开前端地址（compose 的 `frontend` 服务与 Vite dev 均为 `http://localhost:5173/takeaway/`）。顶栏可在 **API** / **仿真** 间切换：

| 模式 | 行为 |
|------|------|
| **API**（默认） | 经 Vite 代理请求 `/api/*` → FastAPI；调度地图约 5s 短轮询刷新；**高德地图渲染深圳福田真实场景** |
| **仿真** | 纯本地 `scenario.ts` 网格样例，不依赖后端 |

开发代理见 `frontend/vite.config.ts`：`/api`、`/health` → `http://localhost:8000`。

### 高德地图 Key（可选，推荐配置）

真实地图需要**两个 Key**（平台类型不同，不能混用）：

1. 在[高德开放平台](https://lbs.amap.com)注册个人开发者 → 应用管理 → 新建应用 → 添加 **Web端(JS API)** Key 与安全密钥 → `cd frontend && cp .env.example .env.local` 填入 `VITE_AMAP_KEY` / `VITE_AMAP_SECURITY_CODE`，重启 Vite。
2. 同一应用下再添加一个 **Web服务** 类型 Key → `cd backend && cp .env.example .env` 填入 `AMAP_REST_KEY`，重启 API（compose 方式则 `AMAP_REST_KEY=xxx docker compose up -d`）。

- 前端 JS Key：渲染高德地图底图与覆盖物；未配置/加载失败自动降级网格示意模式。
- 后端 REST Key：派单写回时调用高德路径规划生成**真实路网路线**（骑手当前位置 → 门店 → 送达点，考虑真实道路与交规），结果缓存 30 分钟；未配置或调用失败自动降级直线，派单流程不受影响。接口链为「电动车路径规划优先 → 骑行路径规划兜底」（部分个人账号电动车资源未开通时自动走骑行）。
- 真实路程/耗时落库到订单（`real_distance_km` / `real_duration_minutes`），前端优先展示；每次派单的汇总（段数、总路程、总耗时、使用接口、**实时路况系数**）随 `agent_stats.real_routes` 返回，GA 收敛统计与之并存。
- **实时路况**：每次派单拉取福田 6 瓦片交通态势，折算耗时系数——GA 速度模型 ÷ 系数（决策随拥堵保守化）、真实耗时 × 系数（超时率随路况波动），系数查询 90s 缓存、失败回退 1.0。
- 存量订单补齐：`POST /api/dispatch/refresh-routes` 幂等补齐（配送中两段、待派单一段预览）；配置 Key 后启动时也会自动补一次。
- 智能体决策层（GA 适应度）始终使用自包含 Haversine 模型，不依赖任何外部 API——满足纲要「智能体依赖自包含」，也保证大规模评估不受配额限制。两层设计的取舍见报告 16.4/16.7。

### 建议验收路径

1. 顶栏保持 **API**，确认调度地图出现种子订单（如 `#1028`）。
2. **下单** → 提交后到 **商家** 填出餐分钟并接单 → 订单进入待派单。
3. **实验** →「按规则预派」→ 待派单变为配送中，骑手页可见在手单。
4. 若 API 未启动，顶栏会出现错误横幅，可点「改用仿真」继续看 UI。

### 常见问题

- **表结构变更后旧卷冲突**：`docker compose down -v && docker compose up --build -d`（会清空本地 Postgres 数据并重新灌种子）。
- **前端仍连不上**：确认 `8000` 端口已监听，且用 Vite `npm run dev`（不要直接打开静态文件，否则没有 `/api` 代理）。

停止 Compose：

```bash
docker compose down
```

## 前端说明

工作台页面（调度地图 / 订单 / 下单 / 商家 / 骑手 / 实验）默认对接 REST：

| 能力 | 接口 |
|------|------|
| 订单列表 / 下单 | `GET/POST /api/orders` |
| 商家接单 | `POST /api/orders/{id}/accept` |
| 商家 / 骑手目录 | `GET /api/merchants`、`GET /api/riders` |
| 规则/贪心/遗传派单 | `POST /api/dispatch/run`（`rules` / `greedy` / `ga`；兼容 `rules_fallback` / `genetic`） |
| 待派池 / 在手单 | `GET /api/orders/pending-pool`、`GET /api/riders/{id}/active-orders` |
| 策略对比（可选） | `POST /api/dispatch/compare`（若 404，前端干跑兜底） |
| 仿真快照 | `GET /api/simulation/status`（优先）、`GET /api/simulation/map` |

API 客户端封装在 `frontend/src/api/`（`TakeawayApiClient` 类）。前端静态资源默认构建到 `/takeaway/` 子路径；站点根仍用 `/api` 与 `/health`。

生产部署示例见 `deploy/nginx*.conf.example`（compose 中的 `frontend` 服务已在容器内完成同样的托管与反代）。

## 后端本机开发

详见 [backend/README.md](backend/README.md)。摘要：

```bash
docker compose up -d db
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

代码以类封装：`TakeawayApplication`、`DatabaseManager`、`*Service`、`*Router`、SQLAlchemy 模型与 Pydantic Schema。调度侧实现规则保底（≥3 分支）与贪心基线；`app.dispatch.ga` 为 Memetic 遗传求解器（GA + 2-opt 局部搜索 + 时间预算 + 热启动）。统一契约：`DispatchService.plan(orders, riders, merchants, mode=…)`。

策略性能评估（纯内存，不依赖数据库，产出报告 16.6 素材）：

```bash
cd backend
python -m scripts.benchmark_dispatch --seeds 8 --orders 12 --riders 5 --out ../docs/benchmark-latest.md
```
