"""演示目录：商家 / 送达点 / 骑手 / 菜品，与江湾区样例对齐。"""

from __future__ import annotations

from dataclasses import dataclass

from app.simulation.grid import GridPoint


@dataclass(frozen=True, slots=True)
class CatalogPlace:
    name: str
    point: GridPoint
    address: str = ""


@dataclass(frozen=True, slots=True)
class CatalogRider:
    name: str
    point: GridPoint


class SimulationCatalog:
    """静态样例池；随机生成时按 seed 从池中抽取或落在网格空白处。"""

    def __init__(self) -> None:
        self.merchants: tuple[CatalogPlace, ...] = (
            CatalogPlace("小满饭堂（滨江店）", GridPoint(235, 554), "滨江路"),
            CatalogPlace("山野咖啡（湖滨店）", GridPoint(283, 198), "湖滨路"),
            CatalogPlace("一碗面（长宁路店）", GridPoint(146, 276), "长宁路"),
            CatalogPlace("南巷小厨", GridPoint(813, 406), "望江路"),
            CatalogPlace("青柠茶事（南岸店）", GridPoint(630, 600), "南岸路"),
            CatalogPlace("阿福生煎", GridPoint(793, 511), "东华广场"),
        )
        self.dropoffs: tuple[CatalogPlace, ...] = (
            CatalogPlace("云栖花园 3 栋", GridPoint(754, 244)),
            CatalogPlace("时代中心 A 座", GridPoint(702, 302)),
            CatalogPlace("金桂里 8 号楼", GridPoint(280, 400)),
            CatalogPlace("星河大厦 B 座", GridPoint(551, 222)),
            CatalogPlace("书香苑东门", GridPoint(354, 383)),
            CatalogPlace("滨江公寓 2 栋", GridPoint(326, 536)),
        )
        self.riders: tuple[CatalogRider, ...] = (
            CatalogRider("赵宁", GridPoint(455, 274)),
            CatalogRider("陈宇", GridPoint(551, 222)),
            CatalogRider("周明远", GridPoint(161, 187)),
            CatalogRider("林晓", GridPoint(702, 302)),
            CatalogRider("李航", GridPoint(775, 598)),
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
        )
        self.extra_merchant_names: tuple[str, ...] = (
            "巷口馄饨",
            "江畔烤鱼",
            "晨光包子铺",
            "绿野沙拉",
            "老街奶茶",
            "海风海鲜面",
        )
        self.extra_rider_names: tuple[str, ...] = (
            "许航",
            "韩雪",
            "唐杰",
            "宋雨",
            "高远",
            "方舟",
        )
        self.extra_dropoff_names: tuple[str, ...] = (
            "晴川苑 1 号",
            "湖畔公馆 C 座",
            "工大东门",
            "市府广场南侧",
            "文创园 5 号楼",
            "滨河停车场旁",
        )
