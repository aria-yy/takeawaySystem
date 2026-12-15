# Astryx 设计系统使用指南

面向「外卖订单 / 调度大屏」等后续 UI 选型的可落地说明。调研日期：2026-12-15。

---

## 1. 仓库是否存在？官方入口

**存在，且未归档。** 拼写为 **Astryx**（不是 Astyx）。

| 类型 | 链接 |
| --- | --- |
| GitHub | https://github.com/meta/astryx |
| 文档站 | https://astryx.atmeta.com |
| Storybook | https://astryx.atmeta.com/storybook/ |
| Sandbox | https://astryx.atmeta.com/sandbox/ |
| Wiki（架构 / 贡献） | https://github.com/meta/astryx/wiki |
| Discord | https://discord.com/invite/XnsUcFykEP |

- **状态**：公开、活跃（调研时约 v0.7.25，**Currently in Beta**）。
- **许可证**：MIT。
- **npm 作用域**：一律用 `@astryxdesign/*`。

**重要坑：** 未加作用域的 npm 包名 `astryx` **不是**本设计系统，是无关包。CLI 请写：

```bash
npx @astryxdesign/cli …
```

相近拼写检索：`meta/astryx` 唯一命中；无官方 `Astyx` 仓库。

---

## 2. 它是什么？

| 维度 | 结论 |
| --- | --- |
| 形态 | **React 19+ 组件库** + **CSS 变量主题（tokens）** + CLI；内部用 StyleX 编写，**消费方通常不感知 StyleX** |
| 不是 | 官方 **Web Components**；官方 **Vue**；成熟官方 **Figma 库** |
| 交付物 | 预编译 CSS/JS（多数场景 **无需** 为 Astryx 配 Babel/PostCSS 插件） |
| 规模 | 150+～200+ 可访问组件、暗色模式、页面模板、agent 友好 CLI |
| 背景 | Meta 内部沉淀约 8 年，号称支撑 13,000+ 应用；Wiki 定位偏 **internal tools** |
| Peer 依赖 | `react` / `react-dom` ≥ 19；`@stylexjs/stylex` ^0.19 |
| 图表 | `@astryxdesign/charts`、`@astryxdesign/vega` 仅 **`@canary`**，尚无稳定版 |

### 主要 npm 包

| 包名 | 用途 |
| --- | --- |
| `@astryxdesign/core` | 组件、主题运行时、工具 |
| `@astryxdesign/cli` | init、组件文档、模板、主题构建、codemod |
| `@astryxdesign/theme-neutral` 等 | 现成主题（见下） |
| `@astryxdesign/build` | 从 StyleX **源码**构建时的插件（多数应用用预编译即可） |
| `@stylexjs/stylex` | peer；仅当你自己写 `stylex.create()` 或 swizzle 源码时才需要编译器 |

### 现成主题（`@astryxdesign/theme-*`）

`neutral`（默认可选起点）、`butter`、`chocolate`、`matcha`、`stone`、`gothic`、`y2k`。

---

## 3. 使用步骤（可落地）

### 3.1 前置条件

1. 项目使用 **React 19+**（Next.js App Router / Vite React 均可）。
2. Node：官方 CLI 文档要求消费侧 **Node ≥ 22.13**（以当前 CLI README 为准）。
3. 若现有栈是 **Vue**：官方不支持；见文末「替代 / 社区口」。

### 3.2 安装

```bash
# 核心 + 主题 + StyleX peer + CLI
npm install @astryxdesign/core @astryxdesign/theme-neutral @stylexjs/stylex
npm install -D @astryxdesign/cli

# 一次性初始化：打印起步步骤，并写入 AGENTS.md / CLAUDE.md（给人和 AI 共用）
npx @astryxdesign/cli init
```

建议在 `package.json` 里加脚本，避免 AI/新人直接敲错路径：

```json
{
  "scripts": {
    "astryx": "node node_modules/@astryxdesign/cli/clients/cli/bin/astryx.mjs"
  }
}
```

版本对齐：把用到的 `@astryxdesign/*` **升到同一版本**；主题与 Core 需匹配。升级后可跑：

```bash
npx @astryxdesign/cli upgrade --from <旧 Core 版本> --apply
```

### 3.3 引入样式 + Theme（Next.js 最简）

CSS **导入顺序有意义**（layer：`reset` → `astryx-base` → `astryx-theme`）。

**`src/app/globals.css`**

```css
@import '@astryxdesign/theme-neutral/fonts.css';
@import '@astryxdesign/core/reset.css';
@import '@astryxdesign/core/astryx.css';
@import '@astryxdesign/theme-neutral/theme.css';
```

**`src/app/providers.tsx`**

```tsx
'use client';

import Link from 'next/link';
import {Theme} from '@astryxdesign/core/theme';
import {LinkProvider} from '@astryxdesign/core/Link';
import {neutralTheme} from '@astryxdesign/theme-neutral/built';

export function Providers({children}: {children: React.ReactNode}) {
  return (
    <Theme theme={neutralTheme} mode="system">
      <LinkProvider component={Link}>{children}</LinkProvider>
    </Theme>
  );
}
```

**`src/app/layout.tsx`**：导入 `globals.css`，用 `<Providers>` 包裹 `{children}`。

> 也可先只导入 `reset.css` + `astryx.css`，再执行 `npx @astryxdesign/cli theme add neutral`，由生成的 `astryx-themes` 模块带上 theme/fonts CSS——**不要两边重复 import fonts/theme**，否则字体会注册两次。

### 3.4 第一个组件

按 **子路径** 导入（利于 tree-shaking；CLI 打印的路径为准）：

```tsx
import {Button} from '@astryxdesign/core/Button';
import {VStack} from '@astryxdesign/core/VStack';

export default function Page() {
  return (
    <VStack gap={2}>
      <Button label="Hello Astryx" variant="primary" onClick={() => alert('Hi!')} />
    </VStack>
  );
}
```

查 API：

```bash
npx @astryxdesign/cli component --list
npx @astryxdesign/cli component Button
npx @astryxdesign/cli docs tokens
npx @astryxdesign/cli template --list
```

### 3.5 与常见框架对接

| 框架 | 官方支持 | 要点 |
| --- | --- | --- |
| **Next.js** | ✅ 一等公民 | 预编译 CSS；示例：`apps/example-nextjs`、`example-nextjs-tailwind`、`example-nextjs-stylex` |
| **Vite + React** | ✅ | 与 Next 同样：CSS import + `<Theme>`；示例：`apps/example-vite-tailwind` |
| **Tailwind v4** | ✅ 桥接 | 需声明 `@layer` 顺序，并导入 `@astryxdesign/core/tailwind-theme.css` |
| **纯 CDN / 无打包** | ✅ 原型可用 | `npx @astryxdesign/cli template --cdn`；React 19 用 import map + esm.sh |
| **Vue** | ❌ 官方无 | 见社区非官方 port（文末） |
| **Remix 等 SSR** | 主题构建友好 | 自定义主题建议 `theme build`，保证首屏 CSS |

**Tailwind 注意：** 已有 Tailwind 的项目要把 Astryx 的 `@layer` **声明放在** `@import "tailwindcss"` **之上**，否则 cascade 会被静默颠倒。细节：`npx @astryxdesign/cli docs styling-libraries/tailwind`。

---

## 4. 设计工作流

### 4.1 设计师用 Figma 还是代码？

| 通道 | 现状（2026-12） |
| --- | --- |
| **代码组件 + Storybook + Sandbox** | **官方主路径** |
| **CLI / MCP / agent 文档** | 官方重点（`init`、`component`、`template`、`build`） |
| **官方 Figma 库 / Code Connect** | **未作为成熟官方通道**；曾有 theme sync 插件提案（#569），已搁置（tabling） |
| **社区 Figma** | 存在自称 **非官方** 的 community 库，不能当单一真相源 |

**建议工作流（实操）：**

1. 产品/设计在 Storybook / Sandbox 对齐组件能力与间距密度。
2. 品牌侧用 **token / `defineTheme`** 定色板与圆角，而不是 fork 每个组件。
3. 需要深度改某一组件时用 `npx @astryxdesign/cli swizzle <Name>` 弹出源码到本仓库维护。
4. Figma 若要用，仅作稿与沟通；**实现以代码主题为准**，避免双源漂移。

### 4.2 定制主题怎么做？

由浅到深：

1. **换现成主题包**  
   `npm i @astryxdesign/theme-matcha` → `npx @astryxdesign/cli theme add matcha`。

2. **扩展现成主题（推荐日常定制）**

   ```ts
   import {defineTheme} from '@astryxdesign/core/theme';
   import {neutralTheme} from '@astryxdesign/theme-neutral/built';

   export const brandTheme = defineTheme({
     extends: neutralTheme,
     // tokens / components / palette seeds …
   });
   ```

   然后：`npx @astryxdesign/cli theme build src/theme.ts`，再 `theme add` 本地 slug。  
   完整字段：`npx @astryxdesign/cli docs theme`、`theme template`、`docs author-a-theme`。

3. **`theme eject`**：完整源码分叉，**不再吃上游主题包更新**——仅在必须完全自有时使用。

4. **单组件覆盖**：`defineTheme` 的 `components` 字段；或运行时 `className` / Tailwind / `xstyle`。

主题本质是 **CSS custom property 覆盖层**，作用域在 `<Theme>` 写入的 `data-astryx-theme` 上；不包 `<Theme>` 时只会落到内置默认，看起来「主题没生效」。

---

## 5. 注意点（版本 / 浏览器 / 外卖调度大屏）

### 5.1 版本与稳定性

- **Beta**：API 可能随小版本演进；升级用官方 `upgrade` codemod。
- **图表包 canary**：大屏图表不要默认依赖 `@astryxdesign/charts` 稳定线；用 **ECharts / Recharts / D3 / Vega**，通过 token 桥接配色（见官方 [Data visualization](https://astryx.atmeta.com/docs/visualization)）。
- SVG/DOM 图可用 `var(--color-data-*)`；Canvas / 配置驱动图表必须用 `useTheme().token()` 或 `resolveThemeTokens()` 拿到**具体颜色值**，不能把 `var(...)` 字符串塞进 chart options。

### 5.2 浏览器支持（官方分 Tier）

依赖：`Popover` API、CSS Anchor Positioning、`light-dark()`。

| Tier | 代表版本 | 体验 |
| --- | --- | --- |
| 1 完整 | Chrome/Edge 125+、Safari 26+、Firefox 147+ | 含锚点定位 |
| 2 可用 | Chrome/Edge 114+、Safari 17+、Firefox 125+ | 浮层可开关，但可能**贴不齐触发器** |
| 3 | 更旧 | 尽力；主题色可能回退 |

**调度大屏 / 内网 B 端**：通常锁定新版 Chrome → 按 **Tier 1** 即可，非常合适。  
**对 C 端老 Safari 占比高**：菜单/日期/Tooltip 等浮层要评估 polyfill 或降级策略。

### 5.3 是否适合「外卖调度大屏」？

| 场景 | 适合度 | 说明 |
| --- | --- | --- |
| **B 端调度台 / 运营后台**（表格、筛选、侧栏、详情、表单、看板骨架） | **高** | Wiki 明确偏 internal tools；有 dashboard 等 page templates；表格/导航/表单成熟 |
| **大屏数据可视化（地图轨迹、实时折线、热力）** | **中（壳层合适，图要自备）** | 用 Astryx 做壳（TopNav / SideNav / Card / Table）；图用 ECharts 等 + token 配色；官方 charts 仍 canary |
| **消费者点餐 App / 营销落地页** | **可用但非主战场** | 可主题化，但消费端强品牌动效、异形卡片往往要大量 `defineTheme` / swizzle；也可只抽 token |

**结论：** 作为外卖项目的 **调度大屏与后台 UI 底座** 是合理方向；把「可视化图层」当成独立集成，不要等 Astryx charts 稳定版再开工。

---

## 6. 入口确认与替代建议

### 6.1 正确入口（无转移）

- 仓库 **`meta/astryx`** 即官方源；homepage `astryx.atmeta.com`。
- 未发现归档或迁移到其他 org 的迹象（调研日仍活跃推送）。

### 6.2 若技术栈不合，替代方向

| 需求 | 建议 |
| --- | --- |
| 必须用 **Vue 3** | 社区非官方移植 [astryx-vue/astryx-vue](https://github.com/astryx-vue/astryx-vue)（`@astryx-vue/core`），**与 Meta 无关**，自行评估维护风险 |
| 要成熟企业级后台 + 中文生态 | Ant Design / Semi / Arco（React）；Element Plus / Naive UI（Vue） |
| 要强数据大屏可视化 | AntV / ECharts 生态；壳层仍可用 Astryx 或上述 UI 库 |
| 要官方 Figma ↔ 代码双向 | 短期别押 Astryx；选已有 Code Connect 的体系（如部分 Ant / Material 链路）或自建 token 同步 |

---

## 7. 推荐「下一步」清单（外卖项目）

1. 确认前端栈为 **React 19**（或接受迁栈 / 评估 astryx-vue）。
2. 拉示例：`git clone https://github.com/meta/astryx.git` → `apps/example-nextjs` 跑通。
3. 在业务仓执行 `install` + `init` + `theme add neutral`，用 CLI `template dashboard` 出一页调度骨架。
4. 用 `defineTheme` 定品牌色；图表用 ECharts，颜色走 `resolveThemeTokens` / CSS 变量。
5. 大屏 Chrome 锁定后，按 Tier 1 测一遍浮层组件即可。

---

## 参考命令速查

```bash
npx @astryxdesign/cli init
npx @astryxdesign/cli component Button
npx @astryxdesign/cli template dashboard
npx @astryxdesign/cli docs theme
npx @astryxdesign/cli docs tokens
npx @astryxdesign/cli theme list
npx @astryxdesign/cli theme add neutral
npx @astryxdesign/cli theme build src/theme.ts
npx @astryxdesign/cli doctor --built .
```

文档入口：https://astryx.atmeta.com/docs/getting-started  
浏览器：https://astryx.atmeta.com/docs/browser-support  
可视化配色：https://astryx.atmeta.com/docs/visualization
