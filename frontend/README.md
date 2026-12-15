# Takeaway · 调度工作台

Node 22.13+、React 19、Vite、Meta Astryx（`@astryxdesign/theme-butter`）。

```bash
npm ci
npm run dev
```

打开终端显示的地址即进入调度地图。顶栏可切换订单、下单、商家、骑手和实验。搜索「小满」或选择骑手标记查看对应订单，点击「路线回放」观察配送过程。按 Esc 退出大屏。

场景使用 `src/scenario.ts` 中的固定样例和 `public/jiangwan.svg` 示意底图，不请求后端。回放只改变地图位置，不会实际派单。详见[界面规范](../docs/ui-style-guide.md)。

检查：`npm run lint`、`npm run build`、`npm run astryx -- doctor --built src`。
