"""调度对比样本目录：订单号以 SAMP50- 开头，覆盖近远距、超时、拼单与高峰。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.enums import OrderStatus


ORDER_PREFIX = "SAMP50-"
ENTITY_PREFIX = "[SAMP50]"


@dataclass(frozen=True, slots=True)
class SampleMerchantSpec:
    key: str
    name: str
    address: str
    grid_x: float
    grid_y: float
    typical_prep_minutes: int


@dataclass(frozen=True, slots=True)
class SampleRiderSpec:
    key: str
    name: str
    grid_x: float
    grid_y: float


@dataclass(frozen=True, slots=True)
class SampleOrderSpec:
    order_no: str
    status: OrderStatus
    shop: str
    rider: str | None
    item: str
    drop: str
    due_min: int | None
    prep: int | None
    created_min_ago: int
    progress: float
    eta_min: int | None
    tags: str
    via: tuple[tuple[float, float], ...] = ()


class SampleDispatchCatalog:
    """固定 56 条调度对比样本；到期时间相对写入时刻，避免隔夜失效。"""

    order_prefix = ORDER_PREFIX
    entity_prefix = ENTITY_PREFIX

    merchants: tuple[SampleMerchantSpec, ...] = (
        SampleMerchantSpec("xiaoman", "小满饭堂（滨江店）", "滨江路", 235.0, 554.0, 18),
        SampleMerchantSpec("coffee", "山野咖啡（湖滨店）", "湖滨路", 283.0, 198.0, 8),
        SampleMerchantSpec("noodle", "一碗面（长宁路店）", "长宁路", 146.0, 276.0, 12),
        SampleMerchantSpec("nanxiang", "南巷小厨", "望江路", 813.0, 406.0, 15),
        SampleMerchantSpec("lime", "青柠茶事（南岸店）", "南岸路", 630.0, 600.0, 6),
        SampleMerchantSpec("afu", "阿福生煎", "东华广场", 793.0, 511.0, 10),
    )
    riders: tuple[SampleRiderSpec, ...] = (
        SampleRiderSpec("zhao", "赵宁", 455.0, 274.0),
        SampleRiderSpec("chen", "陈宇", 551.0, 222.0),
        SampleRiderSpec("zhou", "周明远", 161.0, 187.0),
        SampleRiderSpec("lin", "林晓", 702.0, 302.0),
        SampleRiderSpec("li", "李航", 775.0, 598.0),
    )
    drops: dict[str, tuple[float, float]] = {
        "云栖花园 3 栋": (754.0, 244.0),
        "时代中心 A 座": (702.0, 302.0),
        "金桂里 8 号楼": (280.0, 400.0),
        "星河大厦 B 座": (551.0, 222.0),
        "书香苑东门": (354.0, 383.0),
        "滨江公寓 2 栋": (326.0, 536.0),
        "湖滨近点": (310.0, 210.0),
        "长宁近点": (190.0, 300.0),
        "南巷近点": (790.0, 430.0),
        "南岸近点": (600.0, 575.0),
        "生煎近点": (770.0, 500.0),
        "西北远点": (120.0, 140.0),
        "东南远点": (900.0, 700.0),
    }

    def orders(self) -> tuple[SampleOrderSpec, ...]:
        rows: list[SampleOrderSpec] = []
        rows.extend(self._delivering())
        rows.extend(self._pending_accept())
        rows.extend(self._pending_dispatch())
        return tuple(rows)

    def coverage_tags(self) -> str:
        return " ".join(spec.tags for spec in self.orders())

    def _delivering(self) -> list[SampleOrderSpec]:
        # 配送中：制造骑手负载不均，并给同店拼单留下“已有骑手在送该店”。
        specs = (
            ("D01", "xiaoman", "chen", "番茄牛腩饭", "滨江公寓 2 栋", 22, 0.42, "负载高｜同店在送"),
            ("D02", "xiaoman", "chen", "鸡腿套饭", "书香苑东门", 28, 0.31, "负载高｜同店在送"),
            ("D03", "noodle", "chen", "红烧牛肉面", "金桂里 8 号楼", 18, 0.55, "负载高"),
            ("D04", "nanxiang", "lin", "鱼香肉丝", "星河大厦 B 座", 25, 0.27, "同店在送"),
            ("D05", "lime", "lin", "柠檬茶", "南岸近点", 16, 0.48, "同店在送"),
            ("D06", "afu", "li", "鲜肉生煎", "生煎近点", 20, 0.36, "同店在送"),
            ("D07", "noodle", "zhou", "酸辣粉", "长宁近点", 24, 0.19, "负载中"),
            ("D08", "afu", "li", "鲜肉生煎加蛋", "东南远点", 35, 0.22, "远距｜负载中"),
        )
        rows: list[SampleOrderSpec] = []
        for suffix, shop, rider, item, drop, due_min, progress, tags in specs:
            rows.append(
                SampleOrderSpec(
                    order_no=f"{self.order_prefix}{suffix}",
                    status=OrderStatus.DELIVERING,
                    shop=shop,
                    rider=rider,
                    item=item,
                    drop=drop,
                    due_min=due_min,
                    prep=10,
                    created_min_ago=25,
                    progress=progress,
                    eta_min=max(8, due_min - 4),
                    tags=tags,
                )
            )
        return rows

    def _pending_accept(self) -> list[SampleOrderSpec]:
        # 待接单：不进入待派池，用来区分生命周期。
        specs = (
            ("A01", "xiaoman", "黄焖鸡米饭", "书香苑东门", 70, 6, "待接单｜近距"),
            ("A02", "coffee", "冰美式", "湖滨近点", 55, 4, "待接单｜近距"),
            ("A03", "nanxiang", "番茄炒蛋", "西北远点", 80, 8, "待接单｜远距"),
            ("A04", "lime", "杨枝甘露", "东南远点", 90, 5, "待接单｜远距"),
            ("A05", "afu", "牛肉粉丝汤", "云栖花园 3 栋", 65, 7, "待接单"),
            ("A06", "noodle", "招牌炒河粉", "时代中心 A 座", 75, 9, "待接单｜远距"),
        )
        rows: list[SampleOrderSpec] = []
        for suffix, shop, item, drop, due_min, created_ago, tags in specs:
            rows.append(
                SampleOrderSpec(
                    order_no=f"{self.order_prefix}{suffix}",
                    status=OrderStatus.PENDING_ACCEPT,
                    shop=shop,
                    rider=None,
                    item=item,
                    drop=drop,
                    due_min=due_min,
                    prep=None,
                    created_min_ago=created_ago,
                    progress=0.0,
                    eta_min=None,
                    tags=tags,
                )
            )
        return rows

    def _pending_dispatch(self) -> list[SampleOrderSpec]:
        # 待派单：三种策略对比的主样本。
        # due_min: 负数=已超时；<=20=规则保底临近超时窗口；None=无要求送达时间。
        specs: tuple[tuple[Any, ...], ...] = (
            ("P01", "xiaoman", "番茄牛腩饭", "滨江公寓 2 栋", 12, 18, 8, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P02", "xiaoman", "鸡腿套饭", "书香苑东门", 18, 18, 10, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P03", "xiaoman", "黄焖鸡米饭", "云栖花园 3 栋", 40, 15, 12, "午高峰｜远距｜可拼单", ((354.0, 383.0),)),
            ("P04", "xiaoman", "青椒肉丝饭", "金桂里 8 号楼", -8, 18, 14, "午高峰｜已超时｜可拼单", ()),
            ("P05", "noodle", "红烧牛肉面", "长宁近点", 15, 12, 7, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P06", "noodle", "酸辣粉", "西北远点", 35, 12, 9, "午高峰｜远距｜可拼单", ()),
            ("P07", "noodle", "招牌炒河粉", "时代中心 A 座", 50, 10, 11, "午高峰｜远距｜可拼单", ()),
            ("P08", "nanxiang", "鱼香肉丝", "南巷近点", 16, 15, 6, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P09", "nanxiang", "番茄炒蛋", "星河大厦 B 座", 42, 15, 8, "午高峰｜可拼单", ((833.0, 272.0),)),
            ("P10", "nanxiang", "宫保鸡丁", "金桂里 8 号楼", 90, 12, 10, "午高峰｜远距｜宽裕｜可拼单", ()),
            ("P11", "lime", "柠檬茶", "南岸近点", 10, 6, 5, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P12", "lime", "杨枝甘露", "滨江公寓 2 栋", 38, 6, 7, "午高峰｜可拼单", ()),
            ("P13", "afu", "鲜肉生煎", "生煎近点", 14, 10, 6, "午高峰｜近距｜临近超时｜可拼单", ()),
            ("P14", "afu", "牛肉粉丝汤", "东南远点", 45, 10, 8, "午高峰｜远距｜可拼单", ()),
            ("P15", "coffee", "冰美式", "湖滨近点", 20, 8, 5, "午高峰｜近距｜临近超时｜不可拼单", ()),
            ("P16", "coffee", "拿铁", "云栖花园 3 栋", 55, 8, 7, "午高峰｜远距｜不可拼单", ()),
            ("P17", "xiaoman", "番茄牛腩饭", "时代中心 A 座", 28, 20, 9, "午高峰｜远距｜可拼单", ()),
            ("P18", "nanxiang", "鱼香肉丝", "云栖花园 3 栋", 33, 15, 11, "午高峰｜可拼单", ()),
            ("P19", "coffee", "美式加浓", "湖滨近点", 70, 8, 18, "不可拼单｜近距｜宽裕", ()),
            ("P20", "coffee", "热可可", "书香苑东门", 48, 8, 16, "不可拼单｜远距", ()),
            ("P21", "coffee", "冰摇柠檬茶", "东南远点", 25, 8, 15, "不可拼单｜远距", ()),
            ("P22", "coffee", "燕麦拿铁", "金桂里 8 号楼", -3, 8, 20, "不可拼单｜已超时", ()),
            ("P23", "xiaoman", "鸡腿套饭", "滨江公寓 2 栋", 22, 18, 35, "晚高峰｜近距｜可拼单", ()),
            ("P24", "noodle", "红烧牛肉面", "金桂里 8 号楼", 19, 12, 32, "晚高峰｜临近超时｜可拼单", ()),
            ("P25", "nanxiang", "宫保鸡丁", "南巷近点", 60, 15, 30, "晚高峰｜近距｜宽裕｜可拼单", ()),
            ("P26", "lime", "柠檬茶", "南岸近点", 17, 6, 28, "晚高峰｜临近超时｜可拼单", ()),
            ("P27", "afu", "鲜肉生煎", "星河大厦 B 座", 36, 10, 33, "晚高峰｜可拼单", ((775.0, 598.0), (630.0, 600.0))),
            ("P28", "afu", "牛肉汉堡", "西北远点", 80, 10, 31, "晚高峰｜远距｜宽裕｜可拼单", ()),
            ("P29", "xiaoman", "青椒肉丝饭", "东南远点", 44, 18, 29, "晚高峰｜远距｜可拼单", ()),
            ("P30", "noodle", "酸辣粉", "云栖花园 3 栋", 52, 12, 34, "晚高峰｜远距｜可拼单", ()),
            ("P31", "coffee", "冰美式", "东南远点", 120, 8, 240, "冷门时段｜远距｜宽裕｜不可拼单", ()),
            ("P32", "lime", "杨枝甘露", "西北远点", 110, 6, 220, "冷门时段｜远距｜宽裕｜可拼单", ()),
            ("P33", "nanxiang", "番茄炒蛋", "西北远点", 100, 15, 200, "冷门时段｜远距｜宽裕｜可拼单", ()),
            ("P34", "afu", "鲜肉生煎", "金桂里 8 号楼", 95, 10, 210, "冷门时段｜远距｜宽裕｜可拼单", ()),
            ("P35", "xiaoman", "黄焖鸡米饭", "时代中心 A 座", 130, 18, 260, "冷门时段｜远距｜宽裕｜可拼单", ()),
            ("P36", "noodle", "招牌炒河粉", "东南远点", 115, 12, 230, "冷门时段｜远距｜宽裕｜可拼单", ()),
            ("P37", "lime", "柠檬茶", "书香苑东门", None, 6, 12, "无送达时限｜可拼单", ()),
            ("P38", "xiaoman", "番茄牛腩饭", "滨江公寓 2 栋", 26, 25, 3, "出餐未完成｜近距｜可拼单", ()),
            ("P39", "nanxiang", "鱼香肉丝", "南巷近点", 24, 20, 4, "出餐未完成｜近距｜可拼单", ()),
            ("P40", "coffee", "热拿铁", "湖滨近点", 32, 8, 13, "中等紧迫｜近距｜不可拼单", ()),
            ("P41", "afu", "鲜肉生煎", "生煎近点", 21, 10, 12, "中等紧迫｜近距｜可拼单", ()),
            ("P42", "noodle", "红烧牛肉面", "长宁近点", 8, 12, 5, "临近超时｜近距｜可拼单", ()),
        )
        rows: list[SampleOrderSpec] = []
        for suffix, shop, item, drop, due_min, prep, created_ago, tags, via in specs:
            rows.append(
                SampleOrderSpec(
                    order_no=f"{self.order_prefix}{suffix}",
                    status=OrderStatus.PENDING_DISPATCH,
                    shop=shop,
                    rider=None,
                    item=item,
                    drop=drop,
                    due_min=due_min,
                    prep=prep,
                    created_min_ago=created_ago,
                    progress=0.0,
                    eta_min=None,
                    tags=tags,
                    via=via,
                )
            )
        return rows

    @staticmethod
    def route_points(
        pickup: tuple[float, float],
        drop: tuple[float, float],
        via: tuple[tuple[float, float], ...] = (),
    ) -> list[list[float]]:
        points = [[pickup[0], pickup[1]]]
        for point in via:
            points.append([point[0], point[1]])
        points.append([drop[0], drop[1]])
        return points
