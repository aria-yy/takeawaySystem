import { VStack } from '@astryxdesign/core/VStack'
import { HStack } from '@astryxdesign/core/HStack'
import { Heading } from '@astryxdesign/core/Heading'
import { Text } from '@astryxdesign/core/Text'
import { Button } from '@astryxdesign/core/Button'
import { GridMapBackdrop } from './GridMapBackdrop'

type FirstScreenProps = {
  onEnterDispatch: () => void
  onEnterOrders: () => void
}

export function FirstScreen({
  onEnterDispatch,
  onEnterOrders,
}: FirstScreenProps) {
  return (
    <div className="fengchi-first">
      <GridMapBackdrop />
      <div className="fengchi-first-veil" />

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
