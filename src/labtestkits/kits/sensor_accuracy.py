"""
sensor_accuracy.py  (Kit 2: Temperature sensor accuracy)

At each chamber setpoint (using Kit 1 to wait for stability) it reads every
DUT sensor and the reference sensor N times, averages them and reports:
    error = DUT - reference   and   PASS if |error| <= limit

Works for any temperature sensor: NTC read by firmware, digital sensor IC,
thermocouple, RTD... You only give a function per sensor that returns degC.
"""
from __future__ import annotations

import os
import statistics
from dataclasses import dataclass
from typing import Callable, Dict, Optional

from ..core.clock import RealClock
from ..core.plots import line_plot
from ..core.results import ResultTable, stamp, verdict
from .temp_soak import SoakConfig, run_soak


@dataclass
class AccuracyConfig:
    limit_c: float = 1.0            # pass/fail limit on |DUT - reference|
    samples: int = 10               # readings averaged per setpoint
    sample_interval_s: float = 1.0


def run_sensor_accuracy(chamber, reference: Callable[[], float],
                        sensors: Dict[str, Callable[[], float]],
                        soak: SoakConfig, cfg: AccuracyConfig,
                        out_dir: Optional[str] = "results", clock=None,
                        log: Callable[[str], None] = print) -> Dict:
    clock = clock or RealClock()
    table = ResultTable("sensor_accuracy")

    def measure(sp: float, _ref_now: float) -> Dict:
        refs, readings = [], {n: [] for n in sensors}
        for _ in range(cfg.samples):
            refs.append(reference())
            for name, fn in sensors.items():
                readings[name].append(fn())
            clock.sleep(cfg.sample_interval_s)
        ref = statistics.mean(refs)
        for name, vals in readings.items():
            dut = statistics.mean(vals)
            err = dut - ref
            table.add(setpoint_c=sp, sensor=name, reference_c=round(ref, 3),
                      dut_c=round(dut, 3), error_c=round(err, 3),
                      dut_std_c=round(statistics.pstdev(vals), 4),
                      limit_c=cfg.limit_c, result=verdict(abs(err) <= cfg.limit_c))
            log(f"   {name:<12} dut {dut:7.2f}  ref {ref:7.2f}  err {err:+.2f} degC  "
                f"{verdict(abs(err) <= cfg.limit_c)}")
        return {}

    soak_res = run_soak(chamber, soak, reference=reference, on_stable=measure,
                        clock=clock, log=log)
    passed = bool(table.rows) and soak_res.all_stable and all(r["result"] == "PASS" for r in table.rows)
    per_sensor = {}
    for name in sensors:
        rows = [r for r in table.rows if r["sensor"] == name]
        worst = max((abs(r["error_c"]) for r in rows), default=float("nan"))
        per_sensor[name] = {"worst_error_c": worst,
                            "result": verdict(bool(rows) and all(r["result"] == "PASS" for r in rows))}

    files = []
    if out_dir:
        tag = stamp()
        files += table.save(out_dir, f"sensor_accuracy_{tag}")
        files += soak_res.trace.save(out_dir, f"sensor_accuracy_trace_{tag}")
        series = {n: ([r["setpoint_c"] for r in table.rows if r["sensor"] == n],
                      [r["error_c"] for r in table.rows if r["sensor"] == n]) for n in sensors}
        p = line_plot(series, os.path.join(out_dir, f"sensor_accuracy_error_{tag}.png"),
                      "Sensor error vs temperature", "Setpoint (degC)", "DUT - reference (degC)",
                      hlines=[(cfg.limit_c, f"+{cfg.limit_c}"), (-cfg.limit_c, f"-{cfg.limit_c}")],
                      passed=passed)
        tr = soak_res.trace
        p2 = line_plot({"chamber air": (tr.column("t_s"), tr.column("chamber_c")),
                        "reference": (tr.column("t_s"), tr.column("reference_c")),
                        "setpoint": (tr.column("t_s"), tr.column("setpoint_c"))},
                       os.path.join(out_dir, f"sensor_accuracy_profile_{tag}.png"),
                       "Temperature profile", "Time (s)", "Temperature (degC)", markers=False)
        files += [f for f in (p, p2) if f]
    log(f"[accuracy] overall {verdict(passed)}")
    return {"passed": passed, "per_sensor": per_sensor, "table": table,
            "soak": soak_res, "files": files}
