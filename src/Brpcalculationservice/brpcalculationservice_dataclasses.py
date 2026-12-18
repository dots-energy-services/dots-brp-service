from dataclasses import dataclass
from typing import List

@dataclass
class DayAheadDispatchOutput:
    brp_da_x_buy : List | None = None

@dataclass
class NearRealTimeDispatchOutput:
    near_rt_surplus : float | None = None
    near_rt_shortage : float | None = None
    near_rt_energy : float | None = None
    buy_nrt_brp : float | None = None

@dataclass
class RealTimeSinglePriceDispatchOutput:
    rt_single_surplus : float | None = None
    rt_single_shortage : float | None = None
    rt_single_energy : float | None = None
    rt_single_buy : float | None = None

@dataclass
class RealTimeNewPriceDispatchOutput:
    rt_dual_surplus : float | None = None
    rt_dual_shortage : float | None = None
    rt_dual_energy : float | None = None
    rt_dual_buy : float | None = None

