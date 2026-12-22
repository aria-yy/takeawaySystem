"""演示种子数据：与前端江湾区样例对齐，空库时写入一次。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider


class SeedService:
    """把调度工作台样例落到 Postgres，便于 Compose 联调。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def ensure_demo_data(self) -> None:
        merchant_count = self._session.scalar(select(func.count()).select_from(Merchant)) or 0
        if merchant_count > 0:
            return
        self._write_demo_data()

    def reset_demo_data(self) -> dict[str, int]:
        """显式演示动作：清空当前库中的订单/骑手/商家，再写入江湾种子。

        不会在启动时自动调用。调用方必须由演示操作触发，并确认会覆盖当前演示库。
        """
        self._session.execute(delete(Order))
        self._session.execute(delete(Rider))
        self._session.execute(delete(Merchant))
        self._session.commit()
        self._write_demo_data()
        pending = self._session.scalar(
            select(func.count()).select_from(Order).where(
                Order.status == OrderStatus.PENDING_DISPATCH
            )
        ) or 0
        orders = self._session.scalar(select(func.count()).select_from(Order)) or 0
        return {
            "orders": int(orders),
            "pending_dispatch": int(pending),
            "merchants": int(
                self._session.scalar(select(func.count()).select_from(Merchant)) or 0
            ),
            "riders": int(
                self._session.scalar(select(func.count()).select_from(Rider)) or 0
            ),
        }

    def _write_demo_data(self) -> None:
        merchants = [
            Merchant(
                name="小满饭堂（滨江店）",
                address="滨江路",
                grid_x=235,
                grid_y=554,
                typical_prep_minutes=18,
            ),
            Merchant(
                name="山野咖啡（湖滨店）",
                address="湖滨路",
                grid_x=283,
                grid_y=198,
                typical_prep_minutes=8,
            ),
            Merchant(
                name="一碗面（长宁路店）",
                address="长宁路",
                grid_x=146,
                grid_y=276,
                typical_prep_minutes=12,
            ),
            Merchant(
                name="南巷小厨",
                address="望江路",
                grid_x=813,
                grid_y=406,
                typical_prep_minutes=15,
            ),
            Merchant(
                name="青柠茶事（南岸店）",
                address="南岸路",
                grid_x=630,
                grid_y=600,
                typical_prep_minutes=6,
            ),
            Merchant(
                name="阿福生煎",
                address="东华广场",
                grid_x=793,
                grid_y=511,
                typical_prep_minutes=10,
            ),
        ]
        riders = [
            Rider(name="赵宁", status=RiderStatus.IDLE, grid_x=455, grid_y=274),
            Rider(name="陈宇", status=RiderStatus.DELIVERING, grid_x=551, grid_y=222),
            Rider(name="周明远", status=RiderStatus.DELIVERING, grid_x=161, grid_y=187),
            Rider(name="林晓", status=RiderStatus.DELIVERING, grid_x=702, grid_y=302),
            Rider(name="李航", status=RiderStatus.DELIVERING, grid_x=775, grid_y=598),
        ]
        self._session.add_all(merchants)
        self._session.add_all(riders)
        self._session.flush()

        by_shop = {m.name: m for m in merchants}
        by_rider = {r.name: r for r in riders}
        now = datetime.now(timezone.utc)
        base = now.replace(hour=4, minute=0, second=0, microsecond=0)  # 约北京时间 12:00

        samples: list[dict] = [
            {
                "order_no": "1028",
                "shop": "小满饭堂（滨江店）",
                "item": "番茄牛腩饭",
                "address": "云栖花园 3 栋",
                "due_offset": timedelta(minutes=45),
                "status": OrderStatus.DELIVERING,
                "rider": "陈宇",
                "eta_offset": timedelta(minutes=39),
                "progress": 0.48,
                "route": [[235, 554], [326, 536], [354, 383], [524, 344], [551, 222], [754, 244]],
                "drop": (754, 244),
            },
            {
                "order_no": "1029",
                "shop": "山野咖啡（湖滨店）",
                "item": "冰美式",
                "address": "时代中心 A 座",
                "due_offset": timedelta(minutes=48),
                "status": OrderStatus.PENDING_DISPATCH,
                "route": [[283, 198], [551, 222], [524, 344], [702, 302]],
                "drop": (702, 302),
            },
            {
                "order_no": "1030",
                "shop": "一碗面（长宁路店）",
                "item": "红烧牛肉面",
                "address": "金桂里 8 号楼",
                "due_offset": timedelta(minutes=50),
                "status": OrderStatus.DELIVERING,
                "rider": "周明远",
                "eta_offset": timedelta(minutes=44),
                "progress": 0.13,
                "route": [[146, 276], [161, 187], [391, 208], [354, 383], [280, 400]],
                "drop": (280, 400),
            },
            {
                "order_no": "1031",
                "shop": "南巷小厨",
                "item": "鱼香肉丝",
                "address": "星河大厦 B 座",
                "due_offset": timedelta(minutes=53),
                "status": OrderStatus.DELIVERING,
                "rider": "林晓",
                "eta_offset": timedelta(minutes=49),
                "progress": 0.21,
                "route": [[813, 406], [833, 272], [702, 302], [524, 344], [551, 222]],
                "drop": (551, 222),
            },
            {
                "order_no": "1032",
                "shop": "青柠茶事（南岸店）",
                "item": "柠檬茶",
                "address": "书香苑东门",
                "due_offset": timedelta(minutes=55),
                "status": OrderStatus.PENDING_DISPATCH,
                "route": [[630, 600], [570, 500], [326, 536], [354, 383]],
                "drop": (354, 383),
            },
            {
                "order_no": "1033",
                "shop": "阿福生煎",
                "item": "鲜肉生煎",
                "address": "滨江公寓 2 栋",
                "due_offset": timedelta(minutes=58),
                "status": OrderStatus.DELIVERING,
                "rider": "李航",
                "eta_offset": timedelta(minutes=53),
                "progress": 0.31,
                "route": [[793, 511], [775, 598], [630, 600], [570, 500], [326, 536]],
                "drop": (326, 536),
            },
            {
                "order_no": "1034",
                "shop": "小满饭堂（滨江店）",
                "item": "鸡腿套饭",
                "address": "书香苑东门",
                "due_offset": timedelta(minutes=70),
                "status": OrderStatus.PENDING_ACCEPT,
                "route": [[235, 554], [354, 383]],
                "drop": (354, 383),
            },
            {
                "order_no": "1035",
                "shop": "南巷小厨",
                "item": "番茄炒蛋",
                "address": "金桂里 8 号楼",
                "due_offset": timedelta(minutes=75),
                "status": OrderStatus.PENDING_ACCEPT,
                "route": [[813, 406], [280, 400]],
                "drop": (280, 400),
            },
        ]

        for sample in samples:
            merchant = by_shop[sample["shop"]]
            rider_name = sample.get("rider")
            rider = by_rider.get(rider_name) if rider_name else None
            route = sample["route"]
            drop_x, drop_y = sample["drop"]
            eta_offset = sample.get("eta_offset")
            self._session.add(
                Order(
                    order_no=sample["order_no"],
                    status=sample["status"],
                    merchant_id=merchant.id,
                    rider_id=rider.id if rider else None,
                    items_summary=sample["item"],
                    pickup_address=merchant.name,
                    dropoff_address=sample["address"],
                    required_delivery_at=base + sample["due_offset"],
                    pickup_x=merchant.grid_x,
                    pickup_y=merchant.grid_y,
                    dropoff_x=drop_x,
                    dropoff_y=drop_y,
                    route_points=route,
                    progress=float(sample.get("progress") or 0.0),
                    eta_at=(base + eta_offset) if eta_offset else None,
                )
            )

        self._session.commit()
