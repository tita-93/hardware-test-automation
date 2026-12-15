"""
temp_soak.py  (Kit 1: Temperature step and soak runner)

Steps a climate chamber through setpoints. At each one it waits until a
REFERENCE sensor (on or near the DUT) is really stable, then calls your
measurement function. Stability uses a rolling window instead of a fixed
dwell, so the test never measures too early and never waits too long.

You provide:
    chamber    : object with set_temperature(c) and read_temperature()
                 (pylabbench.BinderMB2 or labtestkits SimChamber)
    reference  : function returning the reference temperature in degC,
                 e.g. lambda: daq.measure_thermistor(101)[0].
                 If None, the chamber's own sensor is used.
    on_stable  : function(setpoint, reference_c) -> dict of measurements.
                 Whatever it returns is added to the results row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

from ..core.adaptive import adaptive_interval
from ..core.clock import RealClock
from ..core.results import ResultTable
from ..core.stability import StabilityDetector


@dataclass
class SoakConfig:
    setpoints_c: Sequence[float] = (0, 25, 50)
    tolerance_c: float = 0.5        # every sample in the window within +/- this of setpoint
    max_spread_c: float = 0.3       # and max-min inside the window at most this
    window_s: float = 300.0         # length of the stability window
    poll_s: float = 10.0            # slowest poll rate (faster near the target)
    timeout_s: float = 7200.0       # give up on a setpoint after this
    return_to_c: Optional[float] = 25.0  # park the chamber here at the end


@dataclass
class SoakResult:
    summary: ResultTable = field(default_factory=lambda: ResultTable("soak_summary"))
    trace: ResultTable = field(default_factory=lambda: ResultTable("soak_trace"))

    @property
    def all_stable(self) -> bool:
        return all(r["stable"] for r in self.summary.rows)


def run_soak(chamber, cfg: SoakConfig,
             reference: Optional[Callable[[], float]] = None,
             on_stable: Optional[Callable[[float, float], Dict]] = None,
             clock=None, log: Callable[[str], None] = print) -> SoakResult:
    clock = clock or RealClock()
    read_ref = reference or chamber.read_temperature
    res = SoakResult()
    t0 = clock.now()
    try:
        for sp in cfg.setpoints_c:
            chamber.set_temperature(sp)
            det = StabilityDetector(sp, cfg.tolerance_c, cfg.window_s, cfg.max_spread_c)
            start = clock.now()
            log(f"[soak] setpoint {sp:.1f} degC")
            stable = False
            ref = read_ref()
            while clock.now() - start < cfg.timeout_s:
                ref = read_ref()
                t = clock.now()
                res.trace.add(t_s=round(t - t0, 1), setpoint_c=sp,
                              chamber_c=round(chamber.read_temperature(), 3),
                              reference_c=round(ref, 3))
                if det.add(t, ref):
                    stable = True
                    break
                # poll faster as we get close, so the window fills with real data
                clock.sleep(min(cfg.poll_s, adaptive_interval(
                    ref, sp, None, bands=((2 * cfg.tolerance_c, cfg.poll_s / 2),),
                    default_s=cfg.poll_s)))
            settle = clock.now() - start
            row = dict(setpoint_c=sp, stable=stable, settle_time_s=round(settle, 1),
                       reference_c=round(ref, 3))
            log(f"[soak]   {'stable' if stable else 'TIMEOUT'} after {settle/60:.1f} min "
                f"(reference {ref:.2f} degC)")
            if stable and on_stable:
                row.update(on_stable(sp, ref) or {})
            res.summary.add(**row)
    finally:
        if cfg.return_to_c is not None:
            try:
                chamber.set_temperature(cfg.return_to_c)
            except Exception:
                pass
    return res
