from app.api.demo import DemoRouter
from app.api.dispatch import DispatchRouter
from app.api.health import HealthRouter
from app.api.merchants import MerchantRouter
from app.api.orders import OrderRouter
from app.api.riders import RiderRouter
from app.api.simulation import SimulationRouter

__all__ = [
    "DemoRouter",
    "DispatchRouter",
    "HealthRouter",
    "MerchantRouter",
    "OrderRouter",
    "RiderRouter",
    "SimulationRouter",
]
