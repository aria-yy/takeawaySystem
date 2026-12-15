import { VStack } from '@astryxdesign/core/VStack'
import { HStack } from '@astryxdesign/core/HStack'
import { Heading } from '@astryxdesign/core/Heading'
import { Text } from '@astryxdesign/core/Text'
import { Button } from '@astryxdesign/core/Button'
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl'
import { GridMapBackdrop } from './GridMapBackdrop'
import { THEME_OPTIONS, type ThemeOption } from './themeOptions'
import type { ThemeSlug } from './astryx-themes'

type FirstScreenProps = {
  themeSlug: ThemeSlug
  onThemeChange: (slug: ThemeSlug) => void
  onEnterDispatch: () => void
  onEnterOrders: () => void
}

export function FirstScreen({
  themeSlug,
  onThemeChange,
  onEnterDispatch,
  onEnterOrders,
}: FirstScreenProps) {
  const active: ThemeOption =
    THEME_OPTIONS.find((t) => t.slug === themeSlug) ?? THEME_OPTIONS[0]

  return (
    <div className="fengchi-first">
      <GridMapBackdrop />
      <div className="fengchi-first-veil" />

      <div className="fengchi-theme-bar">
        <Text type="label" weight="semibold" display="block">
          主题方案（对照 Astryx 官网）
        </Text>
        <SegmentedControl
          label="Astryx 主题方案"
          value={themeSlug}
          onChange={(value) => onThemeChange(value as ThemeSlug)}
          size="sm"
        >
          {THEME_OPTIONS.map((opt) => (
            <SegmentedControlItem
              key={opt.slug}
              value={opt.slug}
              label={opt.label}
            />
          ))}
        </SegmentedControl>
        <Text type="supporting" color="secondary" display="block">
          {active.blurb}
        </Text>
      </div>

      <main className="fengchi-first-content">
        <div className="fengchi-first-stack">
          <VStack gap={5} hAlign="start">
            <Heading level={1} type="display-1" weight="bold">
              <span className="fengchi-brand">蜂驰</span>
            </Heading>

            <div className="fengchi-tagline">
              <Text
                type="large"
                color="secondary"
                display="block"
                textWrap="balance"
              >
                外卖骑手智能调度 — 遗传求解取送，超时更少、路程更短。
              </Text>
            </div>

            <div className="fengchi-map-legend" aria-hidden="true">
              <span className="fengchi-map-legend-item">
                <i className="dot merchant" />
                商家
              </span>
              <span className="fengchi-map-legend-item">
                <i className="dot rider" />
                骑手
              </span>
              <span className="fengchi-map-legend-item">
                <i className="line" />
                配送路线
              </span>
            </div>

            <div className="fengchi-cta">
              <HStack gap={2} wrap="wrap">
                <Button
                  label="进入调度大屏"
                  variant="primary"
                  size="lg"
                  onClick={onEnterDispatch}
                />
                <Button
                  label="进入订单台"
                  variant="secondary"
                  size="lg"
                  onClick={onEnterOrders}
                />
              </HStack>
            </div>
          </VStack>
        </div>
      </main>
    </div>
  )
}
