# Takeaway Backend

Python + FastAPI（类封装 OOP）+ SQLAlchemy + PostgreSQL。

## 本地开发（不经 Compose）

1. 先起 PostgreSQL（可用根目录 Compose 只起数据库）：

```bash
docker compose up -d db
```

2. 安装依赖并启动 API：

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # 按需改 DATABASE_URL / AUTO_DISPATCH
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- 健康检查：`GET http://localhost:8000/health`
- OpenAPI：`http://localhost:8000/docs`
- REST 前缀：`/api`（订单 / 骑手 / 商家 / 调度 / 仿真）
- 空库启动时写入演示种子，并幂等补齐 56 条 `SAMP50-` 调度对比样本；重启不会重复插入

## 调度接口（Stream A）

统一规划契约（与 Stream B 对齐的纯数据快照）::

```text
DispatchService.plan(
  orders: Sequence[PlanOrder],
  riders: Sequence[PlanRider],
  merchants: Sequence[PlanMerchant] | None = None,
  *,
  mode: "rules" | "ga" | "greedy",
  now: datetime | None = None,
) -> list[Assignment]
```

| 模式 | 说明 |
|------|------|
| `rules` | 规则保底：`urgent` / `batch_merchant` / `load_balance` ≥3 分支 |
| `greedy` | 贪心基线（最近取餐点，忽略负载） |
| `ga` | 遗传算法 PDPTW（`GeneticPDPTWSolver`：超时优先 + 总配送时长） |

REST：

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/dispatch/modes` | 可用模式 |
| `POST` | `/api/dispatch/plan` | 只规划不落库 |
| `POST` | `/api/dispatch/compare` | 同一批待派单分别规划三种策略，返回指标、每单原因和规则说明，不写库 |
| `GET` | `/api/dispatch/status` | 待派数量与最近一次实际执行的策略 |
| `POST` | `/api/dispatch/run` | 规划并可自动派单（`mode` 或兼容 `strategy`） |
| `POST` | `/api/dispatch/replan` | 手动触发重规划 |
| `POST` | `/api/demo/reset` | 演示重置：必须 `confirm=true`，覆盖当前库并恢复江湾种子（样本会随清空去掉，下次 API 启动再补） |

重规划钩子：商家接单进入待派池、骑手状态/位置变更、订单送达导致骑手空闲时，在 `AUTO_DISPATCH=true` 下自动调用。

## 订单 / 感知 / 执行

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/orders/pending-pool` | 待派订单池 |
| `POST` | `/api/orders/{id}/accept` | 商家接单 → 待派（可带出餐 ETA） |
| `POST` | `/api/orders/{id}/pickup` | 标记已取餐 |
| `POST` | `/api/orders/{id}/complete` | 送达完成 |
| `POST` | `/api/orders/{id}/cancel` | 取消 |
| `GET` | `/api/riders/{id}/active-orders` | 骑手在手订单 |
| `PATCH` | `/api/riders/{id}` | 更新位置/状态（可触发重规划） |
| `PATCH` | `/api/merchants/{id}` | 更新 `typical_prep_minutes` 等 |

## 仿真（Stream C）

网格 1000×800，可复现 seed：

- `GET /api/simulation/map` · `GET /api/simulation/status`
- `POST /api/simulation/seed` — 清空并重建商家/骑手（可选顺带生成订单）
- `POST /api/simulation/orders/generate` — 按 seed 生成模拟订单
- `POST /api/simulation/place` — 在网格上放置/更新骑手与商家
- CLI：`python -m scripts.seed_simulation --seed 42 --orders 12`

## 目录

```
backend/
  app/
    application.py   # TakeawayApplication 组装
    config.py        # AppSettings
    database.py      # DatabaseManager
    dispatch/        # 可插拔规划器（rules / greedy / ga）
    main.py          # uvicorn 入口
    models/          # SQLAlchemy ORM
    schemas/         # Pydantic
    services/        # 业务服务类
    simulation/      # 网格地图 · 订单生成 · 场景种子
    api/             # 路由类
  scripts/           # 可选种子 CLI
  Dockerfile
  requirements.txt
  pyproject.toml
```

## 测试

```bash
cd backend
pip install -r requirements.txt pytest httpx
pytest -q
```
