# Takeaway · 调度工作台

Node 22.13+、React 19、Vite、Meta Astryx（`@astryxdesign/theme-butter`）。

```bash
npm ci
npm run dev
```

默认 `base` 为 `/takeaway/`（与 ariayy.site 子路径一致），开发请打开终端提示的地址，通常是 `http://localhost:5173/takeaway/`。根路径构建：`VITE_BASE=/ npm run build`。

顶栏可切换订单、下单、商家、骑手和实验；**调度大屏**收起队列并展示网格叠加、多骑手动画与关键指标。实验页可干跑/执行贪心、规则保底与遗传（占位）对比。默认走 FastAPI；可切「仿真」使用 `src/scenario.ts` 样例。详见[界面规范](../docs/ui-style-guide.md)。

检查：`npm run lint`、`npm run build`、`npm run astryx -- doctor --built src`。
