import { useState } from 'react'
import { Theme } from '@astryxdesign/core/theme'
import { AppShell } from '@astryxdesign/core/AppShell'
import { TopNav } from '@astryxdesign/core/TopNav'
import { TopNavHeading } from '@astryxdesign/core/TopNav'
import { TopNavItem } from '@astryxdesign/core/TopNav'
import { SideNav } from '@astryxdesign/core/SideNav'
import { SideNavHeading } from '@astryxdesign/core/SideNav'
import { SideNavSection } from '@astryxdesign/core/SideNav'
import { SideNavItem } from '@astryxdesign/core/SideNav'
import { VStack } from '@astryxdesign/core/VStack'
import { HStack } from '@astryxdesign/core/HStack'
import { Heading } from '@astryxdesign/core/Heading'
import { Text } from '@astryxdesign/core/Text'
import { Button } from '@astryxdesign/core/Button'
import { Badge } from '@astryxdesign/core/Badge'
import { StatusDot } from '@astryxdesign/core/StatusDot'
import { Table } from '@astryxdesign/core/Table'
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl'
import { themes, defaultThemeSlug } from './astryx-themes'

type Surface = 'ops' | 'dispatch'
type Strategy = 'genetic' | 'rules' | 'greedy'

type DemoOrder = {
  id: string
  merchant: string
  status: string
  etaMin: number
}

const DEMO_ORDERS: DemoOrder[] = [
  { id: 'O-1001', merchant: '石板面馆', status: '待派', etaMin: 28 },
  { id: 'O-1002', merchant: '蜂巢简餐', status: '临近超时', etaMin: 8 },
  { id: 'O-1003', merchant: '网格咖啡', status: '配送中', etaMin: 15 },
]

const STRATEGY_LABEL: Record<Strategy, string> = {
  genetic: '遗传调度',
  rules: '规则保底',
  greedy: '贪心基线',
}

function statusBadge(status: string) {
  if (status === '临近超时') return <Badge label={status} variant="warning" />
  if (status === '已超时') return <Badge label={status} variant="error" />
  if (status === '已送达') return <Badge label={status} variant="success" />
  return <Badge label={status} variant="neutral" />
}

function Kpi({
  label,
  value,
  tone,
}: {
  label: string
  value: string
  tone: 'success' | 'warning' | 'neutral'
}) {
  return (
    <VStack
      gap={1}
      padding={3}
      style={{
        minWidth: 140,
        background: 'var(--color-background-card)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
      }}
    >
      <Text type="supporting" color="secondary" display="block">
        {label}
      </Text>
      <HStack gap={2} vAlign="center">
        <StatusDot
          variant={tone === 'neutral' ? 'accent' : tone}
          label={label}
        />
        <Text type="large" weight="semibold" hasTabularNumbers display="block">
          {value}
        </Text>
      </HStack>
    </VStack>
  )
}

export default function App() {
  const [surface, setSurface] = useState<Surface>('ops')
  const [strategy, setStrategy] = useState<Strategy>('genetic')
  const isDispatch = surface === 'dispatch'

  return (
    <Theme
      theme={themes[defaultThemeSlug]}
      mode={isDispatch ? 'dark' : 'light'}
    >
      <AppShell
        height="fill"
        contentPadding={4}
        topNav={
          <TopNav
            heading={
              <TopNavHeading
                heading="蜂驰"
                subheading={
                  isDispatch
                    ? '调度大屏 · 风格演示'
                    : '外卖骑手智能调度 · 风格演示'
                }
              />
            }
            endContent={
              <HStack gap={2} vAlign="center">
                <StatusDot
                  variant={strategy === 'genetic' ? 'success' : 'warning'}
                  label={STRATEGY_LABEL[strategy]}
                  isPulsing={strategy === 'genetic'}
                />
                <Text type="supporting" color="secondary">
                  {STRATEGY_LABEL[strategy]}
                </Text>
              </HStack>
            }
          >
            <TopNavItem
              label="业务端"
              isSelected={!isDispatch}
              onClick={() => setSurface('ops')}
            />
            <TopNavItem
              label="调度大屏"
              isSelected={isDispatch}
              onClick={() => setSurface('dispatch')}
            />
          </TopNav>
        }
        sideNav={
          <SideNav
            collapsible
            header={<SideNavHeading heading="蜂驰" subheading="UI tokens" />}
          >
            <SideNavSection title="演示视图">
              <SideNavItem
                label="业务端规范"
                isSelected={!isDispatch}
                onClick={() => setSurface('ops')}
              />
              <SideNavItem
                label="调度大屏规范"
                isSelected={isDispatch}
                onClick={() => setSurface('dispatch')}
              />
            </SideNavSection>
          </SideNav>
        }
      >
        <VStack gap={5}>
          <VStack gap={2}>
            <Heading level={1}>
              {isDispatch ? '调度大屏壳层' : '业务端壳层'}
            </Heading>
            <Text type="supporting" color="secondary" display="block">
              主题 Stone（@astryxdesign/theme-stone）。本页只演示风格与组件映射，不含完整业务逻辑。
              地图 / 图表另接，见 docs/ui-style-guide.md。
            </Text>
          </VStack>

          <VStack gap={2}>
            <Text type="label" weight="semibold" display="block">
              策略切换（SegmentedControl）
            </Text>
            <SegmentedControl
              label="调度策略"
              value={strategy}
              onChange={(value) => setStrategy(value as Strategy)}
            >
              <SegmentedControlItem value="genetic" label="遗传调度" />
              <SegmentedControlItem value="rules" label="规则保底" />
              <SegmentedControlItem value="greedy" label="贪心基线" />
            </SegmentedControl>
          </VStack>

          <HStack gap={4} wrap="wrap">
            <Kpi
              label="超时率"
              value={strategy === 'genetic' ? '6.2%' : '14.8%'}
              tone={strategy === 'genetic' ? 'success' : 'warning'}
            />
            <Kpi label="待派订单" value="12" tone="neutral" />
            <Kpi label="在途骑手" value="9" tone="neutral" />
          </HStack>

          {isDispatch ? (
            <VStack
              gap={2}
              padding={4}
              style={{
                minHeight: 220,
                border: '1px dashed var(--color-border-emphasized)',
                borderRadius: 'var(--radius-container)',
                background: 'var(--color-background-muted)',
              }}
            >
              <Text type="label" weight="semibold" display="block">
                地图动画槽位（非 Astryx）
              </Text>
              <Text type="supporting" color="secondary" display="block">
                网格地图 / 轨迹动画由业务自研填入此区域。壳层、侧栏与 KPI 使用 Astryx；配色经
                token / resolveThemeTokens 桥接。
              </Text>
            </VStack>
          ) : null}

          <VStack gap={2}>
            <Heading level={2}>待派订单（Table + Badge）</Heading>
            <Table
              data={DEMO_ORDERS}
              idKey="id"
              density={isDispatch ? 'compact' : 'balanced'}
              hasHover
              columns={[
                { key: 'id', header: '订单号' },
                { key: 'merchant', header: '商家' },
                {
                  key: 'status',
                  header: '状态',
                  renderCell: (row) => statusBadge(row.status),
                },
                {
                  key: 'etaMin',
                  header: '剩余分钟',
                  renderCell: (row) => (
                    <Text hasTabularNumbers>{row.etaMin}</Text>
                  ),
                },
              ]}
            />
          </VStack>

          <HStack gap={2} wrap="wrap">
            <Button label="创建模拟订单" variant="primary" />
            <Button label="触发重规划" variant="secondary" />
            <Button label="仅演示" variant="ghost" isDisabled />
          </HStack>

          <Text type="supporting" color="secondary" display="block">
            当前表面：{isDispatch ? 'dark（大屏强制）' : 'light（业务端）'} ·
            字体 Montserrat / Figtree · 间距仅用 Astryx spacing steps
          </Text>
        </VStack>
      </AppShell>
    </Theme>
  )
}
