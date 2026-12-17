# Takeaway · 外卖骑手智能调度

权威本机路径意向：`D:\takeaway_system`。

## 文档

- [项目上下文](docs/project-context.md)
- [功能模块清单](docs/feature-modules.md)
- [调度工作台界面规范](docs/ui-style-guide.md)
- [Astryx 使用指南](docs/astryx-usage.md)

## 仓库结构

```
takeawaySystem/
  frontend/          # React + Vite + Astryx
  backend/           # FastAPI OOP + SQLAlchemy
  docker-compose.yml # postgres + api
  deploy/            # 生产 Nginx 示例（可选）
  docs/
```

## 快速联调（Docker Compose + Vite）

1. 启动数据库与 API：

```bash
docker compose up --build -d
```

- API：`http://localhost:8000`
- 健康检查：`GET /health`
- OpenAPI：`http://localhost:8000/docs`
- PostgreSQL：`localhost:5432`（用户/库/密码均为 `takeaway`）
- 首次启动会写入江湾区演示商家、骑手与订单种子数据

2. 另开终端启动前端（默认走真实 API）：

```bash
cd frontend
npm ci
npm run dev
```

3. 浏览器打开 Vite 地址（默认 base `/takeaway/`，通常 `http://localhost:5173/takeaway/`）。顶栏可在 **API** / **仿真** 间切换：

| 模式 | 行为 |
|------|------|
| **API**（默认） | 经 Vite 代理请求 `/api/*` → FastAPI；调度地图约 5s 短轮询刷新 |
| **仿真** | 纯本地 `scenario.ts` 样例，不依赖后端 |

开发代理见 `frontend/vite.config.ts`：`/api`、`/health` → `http://localhost:8000`。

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

生产可先 `cp deploy/nginx.conf.example deploy/nginx.conf`，再按 `docker-compose.yml` 内注释启用 `web` 服务托管 `frontend/dist` 并反代 `/api`。子路径部署示例见 `deploy/nginx-takeaway.conf.example`。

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

代码以类封装：`TakeawayApplication`、`DatabaseManager`、`*Service`、`*Router`、SQLAlchemy 模型与 Pydantic Schema。调度侧实现规则保底（≥3 分支）与贪心基线；遗传算法包 `app.dispatch.ga` 由 Stream B 接入。统一契约：`DispatchService.plan(orders, riders, merchants, mode=…)`。
