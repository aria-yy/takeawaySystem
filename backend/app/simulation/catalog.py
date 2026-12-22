"""演示目录：深圳福田真实场景的商家 / 送达点 / 骑手（GCJ-02 坐标）。"""

from __future__ import annotations

from dataclasses import dataclass

from app.simulation.geo import GeoPoint


@dataclass(frozen=True, slots=True)
class CatalogPlace:
    name: str
    point: GeoPoint
    address: str = ""


@dataclass(frozen=True, slots=True)
class CatalogRider:
    name: str
    point: GeoPoint


class SimulationCatalog:
    """深圳福田静态样例池；随机生成时按 seed 从池中抽取或落在 GeoFrame 空白处。"""

    def __init__(self) -> None:
        self.merchants: tuple[CatalogPlace, ...] = (
            CatalogPlace("华强北美食城", GeoPoint(114.1095, 22.5465), "华强北路"),
            CatalogPlace("卓悦中心·食通天", GeoPoint(114.0570, 22.5365), "福华路"),
            CatalogPlace("购物公园·星美烘焙", GeoPoint(114.0515, 22.5360), "福华三路"),
            CatalogPlace("岗厦·潮汕砂锅粥", GeoPoint(114.0735, 22.5345), "岗厦路"),
            CatalogPlace("上下沙·沙嘴老灶火锅", GeoPoint(114.0265, 22.5195), "沙嘴路"),
            CatalogPlace("沙尾·肥仔宵夜档", GeoPoint(114.0365, 22.5215), "沙尾路"),
            CatalogPlace("水围·阿飞冰室", GeoPoint(114.0890, 22.5300), "水围街"),
            CatalogPlace("皇岗·云吞世家", GeoPoint(114.0805, 22.5245), "皇岗公园一街"),
            CatalogPlace("石厦·黄焖鸡米饭", GeoPoint(114.0475, 22.5240), "石厦北一街"),
            CatalogPlace("彩田·茶百道", GeoPoint(114.0705, 22.5565), "彩田路"),
        )
        self.dropoffs: tuple[CatalogPlace, ...] = (
            CatalogPlace("时代金融中心 A 座", GeoPoint(114.0620, 22.5400)),
            CatalogPlace("市民中心东厅", GeoPoint(114.0575, 22.5470)),
            CatalogPlace("深圳会展中心 6 号馆", GeoPoint(114.0610, 22.5330)),
            CatalogPlace("大百汇大厦", GeoPoint(114.0825, 22.5355)),
            CatalogPlace("上沙花园 5 栋", GeoPoint(114.0285, 22.5185)),
            CatalogPlace("下沙滨海小区 2 栋", GeoPoint(114.0235, 22.5155)),
            CatalogPlace("沙尾大厦", GeoPoint(114.0385, 22.5225)),
            CatalogPlace("新洲花园 9 栋", GeoPoint(114.0425, 22.5275)),
            CatalogPlace("水围村 136 栋", GeoPoint(114.0885, 22.5330)),
            CatalogPlace("皇洲花园 3 栋", GeoPoint(114.0830, 22.5290)),
        )
        self.riders: tuple[CatalogRider, ...] = (
            CatalogRider("赵宁", GeoPoint(114.0660, 22.5410)),
            CatalogRider("陈宇", GeoPoint(114.0850, 22.5320)),
            CatalogRider("周明远", GeoPoint(114.0520, 22.5280)),
            CatalogRider("林晓", GeoPoint(114.1090, 22.5455)),
            CatalogRider("李航", GeoPoint(114.0345, 22.5210)),
            CatalogRider("许航", GeoPoint(114.0480, 22.5245)),
            CatalogRider("韩雪", GeoPoint(114.0785, 22.5250)),
            CatalogRider("唐杰", GeoPoint(114.0985, 22.5505)),
        )
        self.menu_items: tuple[str, ...] = (
            "番茄牛腩饭",
            "冰美式",
            "红烧牛肉面",
            "鱼香肉丝",
            "柠檬茶",
            "鲜肉生煎",
            "鸡腿套饭",
            "番茄炒蛋",
            "黄焖鸡米饭",
            "招牌炒河粉",
            "酸辣粉",
            "牛肉汉堡",
            "潮汕砂锅粥",
            "杨枝甘露",
        )
        self.extra_merchant_names: tuple[str, ...] = (
            "老乡鸡（福田店）",
            "面点王（深南店）",
            "探鱼（购物公园店）",
            "永和大王（岗厦店）",
            "真功夫（皇岗店）",
            "绝味鸭脖（沙尾店）",
        )
        self.extra_rider_names: tuple[str, ...] = (
            "宋雨",
            "高远",
            "方舟",
            "陈星",
            "何洁",
            "罗强",
        )
        self.extra_dropoff_names: tuple[str, ...] = (
            "岗厦村 12 栋",
            "长福花园 7 栋",
            "福民新区 5 栋",
            "金地花园 4 栋",
            "沙嘴村一坊 8 栋",
            "皇岗村 66 栋",
        )
