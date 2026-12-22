"""演示种子数据：深圳福田真实场景（GCJ-02 坐标），空库时写入一次。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import OrderStatus, RiderStatus
from app.models.merchant import Merchant
from app.models.order import Order
from app.models.rider import Rider


class SeedService:
    """把福田调度工作台样例落到 Postgres，便于 Compose 联调。"""

    def __init__(self, session: Session) -> None:
        self._session = session

    def ensure_fresh_due_times(self) -> int:
        """演示库保鲜：未完成订单的送达时限若已过期，按整天顺延到未来。

        演示库放置多日后时限自然过期（全部"已超时"），此处把 due/eta 平移
        N 个整天，保持相对结构不变。返回顺延的订单数。
        """
        from datetime import timedelta

        now = datetime.now(timezone.utc)
        orders = list(
            self._session.scalars(
                select(Order).where(
                    Order.status.notin_([OrderStatus.DELIVERED, OrderStatus.CANCELLED]),
                    Order.required_delivery_at.is_not(None),
                )
            ).all()
        )
        shifted = 0
        for order in orders:
            due = order.required_delivery_at
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            if due >= now:
                continue
            days = math.ceil((now - due).total_seconds() / 86400)
            shift = timedelta(days=days)
            order.required_delivery_at = due + shift
            if order.eta_at is not None:
                eta = order.eta_at
                if eta.tzinfo is None:
                    eta = eta.replace(tzinfo=timezone.utc)
                order.eta_at = eta + shift
            shifted += 1
        if shifted:
            self._session.commit()
        return shifted

    def ensure_demo_data(self) -> None:
        merchant_count = self._session.scalar(select(func.count()).select_from(Merchant)) or 0
        if merchant_count > 0:
            return

        merchants = [
            Merchant(
                name="华强北美食城",
                address="华强北路",
                lng=114.1095,
                lat=22.5465,
                typical_prep_minutes=18,
            ),
            Merchant(
                name="卓悦中心·食通天",
                address="福华路",
                lng=114.0570,
                lat=22.5365,
                typical_prep_minutes=8,
            ),
            Merchant(
                name="岗厦·潮汕砂锅粥",
                address="岗厦路",
                lng=114.0735,
                lat=22.5345,
                typical_prep_minutes=12,
            ),
            Merchant(
                name="上下沙·沙嘴老灶火锅",
                address="沙嘴路",
                lng=114.0265,
                lat=22.5195,
                typical_prep_minutes=15,
            ),
            Merchant(
                name="水围·阿飞冰室",
                address="水围街",
                lng=114.0890,
                lat=22.5300,
                typical_prep_minutes=6,
            ),
            Merchant(
                name="石厦·黄焖鸡米饭",
                address="石厦北一街",
                lng=114.0475,
                lat=22.5240,
                typical_prep_minutes=10,
            ),
        ]
        riders = [
            Rider(name="赵宁", status=RiderStatus.IDLE, lng=114.0660, lat=22.5410),
            Rider(name="陈宇", status=RiderStatus.DELIVERING, lng=114.0850, lat=22.5320),
            Rider(name="周明远", status=RiderStatus.DELIVERING, lng=114.0520, lat=22.5280),
            Rider(name="林晓", status=RiderStatus.DELIVERING, lng=114.1090, lat=22.5455),
            Rider(name="李航", status=RiderStatus.DELIVERING, lng=114.0345, lat=22.5210),
        ]
        self._session.add_all(merchants)
        self._session.add_all(riders)
        self._session.flush()

        by_shop = {m.name: m for m in merchants}
        by_rider = {r.name: r for r in riders}
        # 时限锚定「当前时刻」（截断到分钟）：偏移量固定保证各订单相对顺序可复现，
        # 但绝对时间随演示时刻推进——否则下午演示时全部订单天然超时（超时率 100% bug）。
        base = datetime.now(timezone.utc).replace(second=0, microsecond=0)

        samples: list[dict] = [
            {
                "order_no": "1028",
                "shop": "卓悦中心·食通天",
                "item": "番茄牛腩饭",
                "address": "时代金融中心 A 座",
                "due_offset": timedelta(minutes=45),
                "status": OrderStatus.PICKED_UP,
                "rider": "陈宇",
                "eta_offset": timedelta(minutes=39),
                "progress": 0.48,
                "drop": (114.0620, 22.5400),
            },
            {
                "order_no": "1029",
                "shop": "水围·阿飞冰室",
                "item": "冰美式",
                "address": "水围村 136 栋",
                "due_offset": timedelta(minutes=48),
                "status": OrderStatus.PENDING_DISPATCH,
                "drop": (114.0885, 22.5330),
            },
            {
                "order_no": "1030",
                "shop": "华强北美食城",
                "item": "红烧牛肉面",
                "address": "大百汇大厦",
                "due_offset": timedelta(minutes=50),
                "status": OrderStatus.PICKED_UP,
                "rider": "林晓",
                "eta_offset": timedelta(minutes=44),
                "progress": 0.13,
                "drop": (114.0825, 22.5355),
            },
            {
                "order_no": "1031",
                "shop": "岗厦·潮汕砂锅粥",
                "item": "鱼香肉丝",
                "address": "市民中心东厅",
                "due_offset": timedelta(minutes=53),
                "status": OrderStatus.PICKED_UP,
                "rider": "周明远",
                "eta_offset": timedelta(minutes=49),
                "progress": 0.21,
                "drop": (114.0575, 22.5470),
            },
            {
                "order_no": "1032",
                "shop": "石厦·黄焖鸡米饭",
                "item": "柠檬茶",
                "address": "新洲花园 9 栋",
                "due_offset": timedelta(minutes=55),
                "status": OrderStatus.PENDING_DISPATCH,
                "drop": (114.0425, 22.5275),
            },
            {
                "order_no": "1033",
                "shop": "上下沙·沙嘴老灶火锅",
                "item": "鲜肉生煎",
                "address": "上沙花园 5 栋",
                "due_offset": timedelta(minutes=58),
                "status": OrderStatus.PICKED_UP,
                "rider": "李航",
                "eta_offset": timedelta(minutes=53),
                "progress": 0.31,
                "drop": (114.0285, 22.5185),
            },
            {
                "order_no": "1034",
                "shop": "卓悦中心·食通天",
                "item": "鸡腿套饭",
                "address": "深圳会展中心 6 号馆",
                "due_offset": timedelta(minutes=70),
                "status": OrderStatus.PENDING_ACCEPT,
                "drop": (114.0610, 22.5330),
            },
            {
                "order_no": "1035",
                "shop": "华强北美食城",
                "item": "番茄炒蛋",
                "address": "皇洲花园 3 栋",
                "due_offset": timedelta(minutes=75),
                "status": OrderStatus.PENDING_ACCEPT,
                "drop": (114.0830, 22.5290),
            },
        ]

        for sample in samples:
            merchant = by_shop[sample["shop"]]
            rider_name = sample.get("rider")
            rider = by_rider.get(rider_name) if rider_name else None
            drop_lng, drop_lat = sample["drop"]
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
                    pickup_lng=merchant.lng,
                    pickup_lat=merchant.lat,
                    dropoff_lng=drop_lng,
                    dropoff_lat=drop_lat,
                    route_points=[
                        [merchant.lng, merchant.lat],
                        [drop_lng, drop_lat],
                    ],
                    progress=float(sample.get("progress") or 0.0),
                    eta_at=(base + eta_offset) if eta_offset else None,
                )
            )

        self._session.commit()
