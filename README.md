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
  frontend/          # React + Vite + Astryx（已有）
  backend/           # FastAPI OOP + SQLAlchemy
  docker-compose.yml # postgres + api
  deploy/            # 生产 Nginx 示例（可选）
  docs/
```

## 快速启动（Docker Compose）

```bash
docker compose up --build -d
```

- API：`http://localhost:8000`
- 健康检查：`GET /health`
- OpenAPI：`http://localhost:8000/docs`
- PostgreSQL：`localhost:5432`（用户/库/密码均为 `takeaway`）

停止：

```bash
docker compose down
```

## 前端（本机 npm，不进 Compose 默认栈）

前端日常仍用 Vite 开发服务器；Compose 默认只起 **db + api**。生产可先 `cp deploy/nginx.conf.example deploy/nginx.conf`，再按 `docker-compose.yml` 内注释启用 `web` 服务托管 `frontend/dist` 并反代 `/api`。

```bash
cd frontend
npm ci
npm run dev
```

开发时可将 Vite 代理到 API（见 `frontend/vite.config.ts` 的 `/api` → `http://localhost:8000`）。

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

骨架 REST（前缀 `/api`）：

| 资源 | 方法 |
|------|------|
| `/api/orders` | GET / POST / GET:{id} / PATCH:{id} |
| `/api/riders` | GET / POST / GET:{id} / PATCH:{id} |
| `/api/merchants` | GET / POST / GET:{id} |
| `/api/dispatch/run` | POST（占位，无调度算法） |

代码以类封装：`TakeawayApplication`、`DatabaseManager`、`*Service`、`*Router`、SQLAlchemy 模型与 Pydantic Schema。
