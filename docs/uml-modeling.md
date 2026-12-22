# UML 系统建模（纲要要求②：用例图、类图、顺序图）

对应纲要「技术底线②：UML 2.x 用例图、类图、顺序图缺一不可」与报告第 5 章。

- 交付报告用图：`docs/uml/` 下三个 PlantUML 源文件，渲染方式为 VSCode PlantUML 插件，或粘贴到 <https://www.plantuml.com/plantuml>。
- 本页内嵌 Mermaid 版本便于在仓库/IDE 中直接预览，与 PlantUML 源内容一致。

## 1. 用例图

```mermaid
graph LR
    Customer(["顾客"])
    Merchant(["商家"])
    Rider(["骑手"])
    Admin(["调度员/管理员"])

    subgraph 外卖骑手智能调度系统
      UC_Place([提交订单])
      UC_Cancel([取消订单])
      UC_Accept([商家接单])
      UC_RiderStatus([管理骑手状态 上线/下线/位置上报])
      UC_Pickup([骑手取货])
      UC_Deliver([骑手送达])
      UC_Map([查看调度地图])
      UC_Manual([手动触发调度])
      UC_Mode([切换调度策略 rules/greedy/ga])
      UC_Exp([运行策略对比实验])
      UC_Metrics([查看运行指标])
      UC_Sim([生成可复现仿真数据])
      UC_Decide([决策：调度智能体规划])
      UC_Replan([自动重规划])
    end

    Customer --- UC_Place
    Customer --- UC_Cancel
    Merchant --- UC_Accept
    Rider --- UC_RiderStatus
    Rider --- UC_Pickup
    Rider --- UC_Deliver
    Admin --- UC_Map
    Admin --- UC_Manual
    Admin --- UC_Mode
    Admin --- UC_Exp
    Admin --- UC_Metrics
    Admin --- UC_Sim
    UC_Manual -.include.-> UC_Decide
    UC_Accept -.extend.-> UC_Replan
    UC_RiderStatus -.extend.-> UC_Replan
    UC_Deliver -.extend.-> UC_Replan
    UC_Replan -.include.-> UC_Decide
```

## 2. 类图

```mermaid
classDiagram
    class TakeawayApplication {
        -AppSettings settings
        -DatabaseManager db
        +create() FastAPI
    }
    TakeawayApplication *-- AppSettings
    TakeawayApplication *-- DatabaseManager
    TakeawayApplication o-- OrderRouter
    TakeawayApplication o-- DispatchRouter
    TakeawayApplication o-- SimulationRouter

    class OrderRouter
    class DispatchRouter
    class SimulationRouter

    class DispatchService {
        +plan(orders, riders, merchants, mode, now) List~Assignment~
        +replan(trigger, mode) DispatchResult
        -_sensing_maps(riders)
    }
    OrderRouter ..> DispatchService
    DispatchRouter ..> DispatchService
    DispatchService ..> DispatchPlanner
    DispatchService ..> OrderMapper

    class DispatchPlanner {
        <<abstract>>
        +plan(orders, riders, merchants, now)* List~Assignment~
    }
    DispatchPlanner <|-- RulesPlanner
    DispatchPlanner <|-- GreedyPlanner
    DispatchPlanner <|-- GeneticPDPTWSolver

    class RulesPlanner {
        -_pick_urgent()
        -_pick_batch_merchant()
        -_pick_load_balance()
    }
    class GeneticPDPTWSolver
    GeneticPDPTWSolver *-- GeneticConfig
    GeneticPDPTWSolver *-- GeneticOperators
    GeneticPDPTWSolver ..> RouteEvaluator
    GeneticPDPTWSolver ..> RouteLocalSearch
    GeneticPDPTWSolver ..> GAPlanResult
    RouteEvaluator ..> Chromosome
    RouteEvaluator ..> EvaluatedPlan
    RouteEvaluator ..> DistanceProvider

    class RouteLocalSearch {
        +improve_route(stops) StopSeq
        +improve_chromosome(chromosome) Chromosome
    }
    class GAPlanResult {
        generations_run
        evaluations
        score_history
        wall_ms
    }
    class DistanceProvider {
        <<abstract>>
        +distance_m(a, b)* float
    }
    DistanceProvider <|-- HaversineDistanceProvider

    class PlanOrder
    class PlanRider
    class PlanMerchant
    class RouteStop
    class Assignment
    Assignment *-- RouteStop
```

要点：规划器全部继承 `DispatchPlanner` ABC，输入输出是与 ORM 解耦的纯 dataclass 快照（`app/dispatch/types.py`），可插拔替换策略；距离统一经 `DistanceProvider`（Haversine × 道路系数，米），GA 求解器为 Memetic 结构（`RouteLocalSearch` 2-opt 精修，`GAPlanResult` 携带收敛统计）。

## 3. 顺序图（智能体「感知-决策-执行」闭环）

```mermaid
sequenceDiagram
    actor M as 商家
    participant Api as OrderRouter
    participant Svc as OrderService
    participant D as DispatchService
    participant A as GeneticPDPTWSolver
    participant E as RouteEvaluator
    participant DB as DatabaseManager

    M->>Api: POST /api/orders/{id}/accept
    Api->>Svc: accept(order_id)
    Svc->>DB: 订单进入待派池
    Svc->>D: replan(trigger="order_accepted", mode="ga")

    rect rgb(235,245,255)
    Note over D,DB: 感知
    D->>DB: 读取订单/骑手/商家
    D->>D: OrderMapper 转纯 dataclass 快照
    end

    rect rgb(255,245,225)
    Note over A,E: 决策（遗传算法求解 PDPTW）
    D->>A: plan(orders, riders, merchants, now)
    A->>A: 初始化种群（取送顺序+骑手分配）
    loop 迭代至收敛
        A->>E: evaluate(chromosome)
        E-->>A: 适应度 = 超时单×10000 + 总时长
        A->>A: 选择/交叉/变异
    end
    A-->>D: list[Assignment]
    end

    D->>DB: 写回派单结果
    D-->>Svc: DispatchResult
    Svc-->>Api: 接单成功，已派单
    Note over D: 骑手状态变更、订单送达\n均自动触发 replan（执行→感知闭环）
```
