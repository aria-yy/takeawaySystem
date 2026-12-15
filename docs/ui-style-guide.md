# 蜂驰 · UI 风格与规范（Astryx）

> 产品：蜂驰外卖骑手智能调度  
> 范围：**视觉方向与界面规范**（非完整业务实现）  
> 设计系统：Meta **Astryx**（`@astryxdesign/*`，React 19+）  
> 配套：仓库 `frontend/` 为最小 Vite + React + Stone 主题演示骨架  
> 权威本地路径意向：`D:\takeaway_system`（与 Library 冲突时以本机为准）

---

## 1. 视觉方向（一句话）

**暖石板色的运营工具气质**：冷静、可读、偏 B 端密度；业务端浅色为主，调度大屏强制深色；品牌信号来自石板中性色 + 语义状态色，而不是营销紫或奶油衬线风。

| 要 | 不要 |
| --- | --- |
| Stone 暖中性、Montserrat 标题 / Figtree 正文 | 紫白渐变、奶油底 + 衬线标题 + 陶土强调 |
| 表格 / 筛选 / 侧栏为主的工具布局 | 报纸分栏、全站卡片堆砌、英雄区贴纸徽章 |
| 语义色表达超时 / 成功 / 警告 | 靠彩虹分类色堆信息层级 |
| 大屏「壳层 Astryx + 地图/图表另接」 | 等官方 `@astryxdesign/charts` 稳定版再开工 |
| 首屏：软氛围色 + 产品预览窗（调度台 mock） | 蓝图格子线 / 虚线路线墙纸铺满背景 |

---

## 2. 选用主题与理由

| 项 | 决策 |
| --- | --- |
| **主题包（待确认）** | 首屏可切换对比：**Butter / Matcha / Y2K / Stone**（默认演示 **Butter**，因 Stone 灰白反馈不佳） |
| **版本对齐** | 与 `@astryxdesign/core` 同版本（当前演示为 `0.7.25`） |
| **色模式** | 业务端浅色；**调度大屏：强制 `mode="dark"`** |
| **轻定制** | 选定主题后再 `defineTheme({ extends })`；**不要** `theme eject` |
| **官网对照** | [Sandbox Themes](https://astryx.atmeta.com/sandbox/themes/) · [Butter palette](https://astryx.atmeta.com/sandbox/pages/butter-palette/) · [Y2K palette](https://astryx.atmeta.com/sandbox/pages/y2k-palette/) |

**方案速览（请用户拍板其一）**

| 主题 | 观感 | 适合度备注 |
| --- | --- | --- |
| **Butter** | 金黄油底 + **高饱和蓝**强调；Sarina / Outfit | 饱和度高、精神；偏消费感但仍清晰可读 |
| **Matcha** | 抹茶绿有机色板；DM Sans / Playwrite | 餐饮联想强；浅底偏暖绿，非灰白 |
| **Y2K** | 高饱和流行色 + 跳色；Poppins / Crimson Text | 最跳；是否过玩需路演语境判断 |
| **Stone** | 暖石板灰；Montserrat / Figtree | 冷静运营感；已反馈「灰白、背景虚」 |
| Gothic | 仅暗色大气 | 可作大屏专用，不宜作全站浅色默认 |
| Chocolate | 暖棕 + 衬线标题 | 易撞奶油衬线默认审美，首轮未放入切换器 |

安装与接线见 [Astryx 使用指南](astryx-usage.md)；`frontend/` 已 `theme add` butter / matcha / y2k / stone。

---

## 3. 色板与语义色（原则）

组件**只消费语义 token**，不硬编码色值。Stone 语义映射（示意，以主题包 CSS 变量为准）：

| 角色 | Token（示例） | 用途 |
| --- | --- | --- |
| 页面底 | `--color-background-body` | App 背景（浅 ≈ `#f0f0f7`，深 ≈ `#101018`） |
| 工作面 | `--color-background-surface` / `--color-background-card` | 主内容区、面板 |
| 主文字 | `--color-text-primary` | 标题、关键数字 |
| 次文字 | `--color-text-secondary` | 说明、元数据 |
| 强调 / 主按钮 | `--color-accent` + `--color-on-accent` | CTA、选中态（Stone 为近黑 / 近白石板，非高饱和彩） |
| 边框 | `--color-border` / `--color-border-emphasized` | 分割、表格线 |
| 成功 | `--color-success` | 已送达、实验优胜 |
| 警告 | `--color-warning` | 临近超时、规则保底运行中 |
| 错误 | `--color-error` | 已超时、派单失败 |
| 图表系列 | `--color-data-categorical-*` | ECharts 等系列色（见 §7） |

**蜂驰业务语义约定**

| 业务状态 | UI 表达 |
| --- | --- |
| 待派 / 进行中 | `Badge` `neutral` 或 `info`；大屏用 `StatusDot` + 文字 |
| 临近超时 | `warning` |
| 已超时 | `error`（列表中稀疏使用实心 Badge，忌每行一颗） |
| 智能调度优胜 / 准时 | `success` |
| 规则保底 / 贪心基线 | 用文字标签区分策略名，**不要**用紫色专属色绑死品牌 |

分类色（blue / teal / orange…）仅用于「多系列对比」（如多骑手轨迹图例），不充当主品牌色。

---

## 4. 字体与排版

| 用途 | 字体（Stone 内置） | 用法 |
| --- | --- | --- |
| 标题 / 品牌名 | **Montserrat** | `Heading`、TopNav 产品名「蜂驰」 |
| 正文 / 表单 / 表格 | **Figtree** | `Text type="body" \| "label" \| "supporting"` |
| 代码 / 调试 ID | JetBrains Mono（主题 code 栈） | 订单号可 `type="code"` 或 tabular numbers |

原则：

- 页面主标题用 `Heading`，正文用 `Text`，**禁止**裸 HTML 自带系统字体堆叠覆盖主题。
- 大屏 KPI 数字：`Text` + `hasTabularNumbers`，字号用 `large` / display，避免装饰性衬线。
- 中文回退：主题栈会落到系统无衬线；保持字重 `medium` / `semibold`，勿再引入第二套展示字体。

---

## 5. 间距、圆角与密度

| 维度 | 规范 |
| --- | --- |
| 间距 | 只用 Astryx spacing step：`0 / 0.5 / 1 / 1.5 / 2 / 3 / 4 / 5 / 6 / 8 / 10`（`VStack` / `HStack` / `AppShell` 的 `gap` / `padding`） |
| 业务端密度 | 表格默认 `density="balanced"`；筛选条与工具栏 `gap={2}`～`3` |
| 大屏密度 | 表格可 `compact`；KPI 区间距 `gap={4}`～`6`，保证投影可读 |
| 圆角 | 用 `--radius-element` / `--radius-container`；**不要**全站 `rounded-full` 胶囊堆 |
| 阴影 | 少用；浮层跟组件默认，大屏避免多层 glow |
| 卡片 | **默认不用卡片装饰**；仅交互容器或大屏指标块需要表面对比时用 `Card` / surface token |

---

## 6. 关键页面清单（按模块）

仅覆盖立项已有能力（下单 / 接单 / 流转 / 调度 / 仿真 / 大屏）。**不含**支付、评价、会员、客服等未立项能力。

### 6.1 业务端（浅色优先）

| 页面 / 视图 | 所属模块 | 目标用户 | 布局骨架 |
| --- | --- | --- | --- |
| 下单（演示创建模拟单） | 订单与业务流转 / 仿真 | 演示操作员 | `AppShell` + 表单：`Field` / `TextInput` 类 + 主 `Button` |
| 商家接单 / 出餐预估录入 | 订单流转 + 感知 | 商家（演示） | `AppShell` + `Table` 待处理单 + 行内操作 |
| 订单流转列表 | 订单与业务流转 | 平台 | `TopNav` + 筛选 + `Table`（状态 Badge） |
| 骑手状态面板 | 感知与状态采集 | 平台 | `SideNav` 或顶栏切换 + 列表 / 表格（位置、在手单） |
| 派单跟踪 | 执行与派单跟踪 | 平台 | 订单详情 + 时间线式 `List`（取 / 送节点） |
| 策略切换（遗传 / 规则 / 贪心） | 调度引擎 | 实验 / 演示 | `SegmentedControl` 或明确主次按钮组 |
| 实验对比摘要 | 实验评估与对比 | 小组 / 路演 | KPI 行 + 对比 `Table`（超时率等） |

### 6.2 调度大屏（强制暗色）

| 页面 / 视图 | 所属模块 | 布局骨架 |
| --- | --- | --- |
| 调度总览大屏 | 调度可视化与演示大屏 | 全视口 `AppShell`（`height="fill"`）+ 顶栏指标 + **中央地图槽位** + 侧栏待派 / 骑手列表 |
| 策略对比演示 | 大屏 + 实验评估 | 左右分栏或先后跑：基线 vs 智能调度；超时率等 KPI |
| 仿真控制条 | 仿真与订单生成 | 顶栏或底栏：开始 / 暂停 / 重置、场景选择（不进第一视觉喧宾夺主） |

路演第一眼：**品牌「蜂驰」+ 当前策略名 + 1～2 个核心 KPI + 地图动画区**；其余筛选进侧栏。

---

## 7. Astryx 组件映射

| UI 需求 | Astryx 组件 | 备注 |
| --- | --- | --- |
| 页面壳 | `AppShell` | 大屏 `height="fill"`；业务端可 `auto` |
| 顶栏品牌 / 导航 | `TopNav` + `TopNavHeading` + `TopNavItem` | 品牌名放 `heading`，勿只做小字 eyebrow |
| 侧栏信息架构 | `SideNav` + 其 Item / Section | ≥5 个目的地时优先侧栏 |
| 主 / 次操作 | `Button` `primary` / `secondary` / `ghost` | 破坏性用 `destructive` |
| 策略互斥切换 | `SegmentedControl` | 遗传 / 规则 / 贪心 |
| 状态标签 | `Badge`、`StatusDot` | Badge 稀疏；常态用 Dot + 文案 |
| 数据表 | `Table` | 订单池、骑手、对比结果 |
| 表单 | `Field` + 各类 Input | 下单、出餐预估 |
| 空态 | `EmptyState` | 无待派单等 |
| 布局 | `VStack` / `HStack` / `Grid` | 间距走 step |
| 排版 | `Heading` / `Text` | 见 §4 |
| 告警条 | `Banner` / `AlertDialog` | 引擎降级为规则保底时提示 |
| 页面模板参考 | CLI `template dashboard` | 仅作壳参考，按本规范删减卡片与装饰 |

查 API：`npx @astryxdesign/cli component <Name>`。

---

## 8. 暗色模式与调度大屏注意事项

1. **大屏根节点**强制：`<Theme theme={stoneTheme} mode="dark">`（或生成模块的 `themeModes` 写法），不跟随 OS 浅色。
2. 浏览器按 **Tier 1**（Chrome/Edge 新版）验收浮层；内网大屏锁定 Chrome 即可。
3. 对比度：超时红 / 警告黄在暗底上需实测；KPI 用 `hasTabularNumbers`。
4. 少阴影、无发光描边；表面层级靠 `--color-background-muted` / `card` 区分。
5. 动效：地图轨迹与策略切换可有 2～3 处有意动效；尊重 `prefers-reduced-motion`。
6. 投影 / 1080p～4K：关键数字与图例字号加大一档；侧栏可 `compact` 表格。

---

## 9. 与调度可视化（地图 / 图表）的边界

| 层 | 负责方 | 说明 |
| --- | --- | --- |
| **壳层 UI** | Astryx | 导航、表格、筛选、表单、Badge、空态、主题 token |
| **网格地图动画** | 业务自研（Canvas / SVG / 自选库） | 立项为网格地图，非真实地图 API；容器用 Astryx 布局槽位 |
| **统计图 / 对比折线** | ECharts / Recharts / D3 / Vega 等 | **不要**默认依赖 `@astryxdesign/charts`（仍为 canary） |
| **配色桥接** | Token → 图表 | SVG 可用 `var(--color-data-*)`；Canvas / ECharts option 必须用 `useTheme().token()` 或 `resolveThemeTokens()` 取**具体色值**，禁止把 `var(...)` 字符串塞进 chart options |

官方可视化说明：https://astryx.atmeta.com/docs/visualization  

**边界一句话**：Astryx 管「像运营后台」；地图与图表管「像调度演示」——二者通过 token 与布局槽位衔接，不互相替代。

---

## 10. 轻定制路线（可选后续）

首期：**零 fork，纯 Stone**。若路演需要更强「蜂」品牌提示，推荐：

```ts
import {defineTheme} from '@astryxdesign/core/theme';
import {stoneTheme} from '@astryxdesign/theme-stone/built';

// 示例：仅微调，具体色值评审后再定；保持石板中性气质
export const fengchiTheme = defineTheme({
  extends: stoneTheme,
  // tokens / components …
});
```

然后 `npx @astryxdesign/cli theme build …` → `theme add` 本地 slug。仍避免紫系主色与奶油衬线组合。

---

## 11. 前端工程约定（演示骨架）

| 项 | 约定 |
| --- | --- |
| 目录 | 仓库 `frontend/`（Vite + React 19 + TypeScript） |
| 样式导入顺序 | `reset.css` → `astryx.css`；主题 CSS/字体由 `src/astryx-themes.ts` 引入（勿重复 import fonts） |
| 根包装 | `<Theme>` + `<AppShell>` |
| 脚本 | `npm run astryx` → CLI；`npm run dev` 看风格演示页 |
| 后端 | 本规范不绑定；后端仍为 Python OOP + PostgreSQL |

---

## 12. 参考

- [Astryx 使用指南](astryx-usage.md)
- [功能模块清单](feature-modules.md)
- [项目上下文](project-context.md)
- Astryx 文档：https://astryx.atmeta.com/docs/getting-started  
- 主题：https://astryx.atmeta.com/docs/theme  

---

*文档版本：2026-12-15 · 仅定风格与规范，不含完整业务功能。*
