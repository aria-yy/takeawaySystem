# Takeaway · 外卖骑手智能调度

权威本机路径意向：`D:\takeaway_system`。

## 文档

- [调度工作台界面规范](docs/ui-style-guide.md)
- [Astryx 使用指南](docs/astryx-usage.md)
- [功能模块清单](docs/feature-modules.md)
- [项目上下文](docs/project-context.md)

## 前端风格演示

```bash
cd frontend
npm ci
npm run dev
```

首屏直接进入调度地图。选择订单或骑手可查看取送点并回放配送路线，也可进入大屏模式。数据为本地仿真样例，未接入调度引擎或真实地图服务。

## 后端（已定，待实现）

Python（纯 OOP）+ PostgreSQL。
