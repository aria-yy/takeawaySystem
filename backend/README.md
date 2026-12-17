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
cp .env.example .env        # 按需改 DATABASE_URL
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- 健康检查：`GET http://localhost:8000/health`
- OpenAPI：`http://localhost:8000/docs`
- REST 前缀：`/api`（订单 / 骑手 / 商家 / 调度）
- 空库启动时写入演示种子；`POST /api/dispatch/run` 支持 `rules_fallback` / `greedy` / `genetic`（PDPTW 遗传）
- 商家接单：`POST /api/orders/{id}/accept`

## 目录

```
backend/
  app/
    application.py   # TakeawayApplication 组装
    config.py        # AppSettings
    database.py      # DatabaseManager
    main.py          # uvicorn 入口
    models/          # SQLAlchemy ORM
    schemas/         # Pydantic
    dispatch/        # 调度 plan 接口 + ga/ 遗传 PDPTW
    services/        # 业务服务类
    api/             # 路由类
  Dockerfile
  requirements.txt
  pyproject.toml
```
