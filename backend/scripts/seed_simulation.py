"""可选 CLI：用可复现 seed 重建仿真场景。

用法（在 backend/ 下，需已配置 DATABASE_URL）:

    python -m scripts.seed_simulation --seed 42 --orders 12
"""

from __future__ import annotations

import argparse

from app.config import get_settings
from app.database import DatabaseManager
from app.simulation.service import SimulationService


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Takeaway simulation scenario")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--merchants", type=int, default=6)
    parser.add_argument("--riders", type=int, default=5)
    parser.add_argument("--orders", type=int, default=0)
    parser.add_argument(
        "--no-clear",
        action="store_true",
        help="追加写入而不清空已有数据",
    )
    args = parser.parse_args()

    database = DatabaseManager(get_settings())
    database.create_tables()
    with database.session_factory() as session:
        result = SimulationService(session).seed_scenario(
            seed=args.seed,
            merchant_count=args.merchants,
            rider_count=args.riders,
            order_count=args.orders,
            clear_existing=not args.no_clear,
        )
        print(
            f"seed={result.seed} cleared={result.cleared} "
            f"merchants={len(result.merchants)} riders={len(result.riders)} "
            f"orders={len(result.orders)}"
        )


if __name__ == "__main__":
    main()
