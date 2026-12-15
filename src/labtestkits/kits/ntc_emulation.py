"""
ntc_emulation.py  (Kit 5: Thermal protection test by NTC emulation)

Tests a charger's (or any device's) temperature protection WITHOUT a
chamber. A programmable resistor replaces the NTC, and the script "tells"
the DUT any temperature by setting the matching resistance.

For each limit (hot and cold) it finds:
  * cut-off temperature : where the DUT stops (current drops below threshold)
  * resume temperature  : where it starts again on the way back
  * hysteresis          : the difference
and compares them with your expected values.

You provide:
    set_resistance(ohm)      any programmable resistor / decade box
    is_active() -> bool      e.g. lambda: smu.measure_current() < -0.01
                             (charging current flowing into the battery)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable, Dict, Optional

from ..core.clock import RealClock
from ..core.ntc import ntc_resistance_ohm
from ..core.plots import line_plot
from ..core.results import ResultTable, stamp, verdict


@dataclass
class NtcEmulationConfig:
    r25_ohm: float = 10_000
    beta_k: float = 3435
    start_c: float = 25.0          # a temperature where the DUT is surely active
    hot_expected_c: float = 45.0
    cold_expected_c: float = 0.0
    tolerance_c: float = 2.0       # allowed error on cut-off temperatures
    search_margin_c: float = 10.0  # sweep this far past the expected limit
    step_c: float = 0.5
    settle_s: float = 2.0          # DUT reaction time after each step


def _sweep(set_r, is_active, cfg, temps, want_active: bool, clock, trace, phase):
    for t in temps:
        set_r(ntc_resistance_ohm(t, cfg.r25_ohm, cfg.beta_k))
        clock.sleep(cfg.settle_s)
        active = bool(is_active())
        trace.add(phase=phase, emulated_c=round(t, 2),
                  resistance_ohm=round(ntc_resistance_ohm(t, cfg.r25_ohm, cfg.beta_k), 1),
                  active=int(active))
        if active == want_active:
            return t
    return None


def _steps(a: float, b: float, step: float):
    n = int(round(abs(b - a) / step))
    sign = 1 if b >= a else -1
    return [a + sign * i * step for i in range(1, n + 1)]


def run_ntc_emulation(set_resistance: Callable[[float], None], is_active: Callable[[], bool],
                      cfg: NtcEmulationConfig, out_dir: Optional[str] = "results", clock=None,
                      log: Callable[[str], None] = print) -> Dict:
    clock = clock or RealClock()
    trace = ResultTable("ntc_emulation_trace")
    summary = ResultTable("ntc_emulation")

    set_resistance(ntc_resistance_ohm(cfg.start_c, cfg.r25_ohm, cfg.beta_k))
    clock.sleep(cfg.settle_s)
    if not is_active():
        raise RuntimeError(f"DUT is not active at {cfg.start_c} degC. Check wiring and is_active().")

    for side, expected, direction in (("hot", cfg.hot_expected_c, +1),
                                      ("cold", cfg.cold_expected_c, -1)):
        far = expected + direction * cfg.search_margin_c
        cut = _sweep(set_resistance, is_active, cfg, _steps(cfg.start_c, far, cfg.step_c),
                     False, clock, trace, f"{side}_out")
        resume = None
        if cut is not None:
            resume = _sweep(set_resistance, is_active, cfg, _steps(cut, cfg.start_c, cfg.step_c),
                            True, clock, trace, f"{side}_back")
        # return to a safe, active point
        set_resistance(ntc_resistance_ohm(cfg.start_c, cfg.r25_ohm, cfg.beta_k))
        clock.sleep(cfg.settle_s)
        ok = cut is not None and abs(cut - expected) <= cfg.tolerance_c and resume is not None
        hyst = None if (cut is None or resume is None) else round(abs(cut - resume), 2)
        summary.add(limit=side, expected_c=expected, cutoff_c=cut, resume_c=resume,
                    hysteresis_c=hyst, tolerance_c=cfg.tolerance_c, result=verdict(ok))
        log(f"[ntc] {side:<4} cut-off {cut} degC  resume {resume} degC  "
            f"hysteresis {hyst}  expected {expected}+/-{cfg.tolerance_c}  {verdict(ok)}")

    passed = all(r["result"] == "PASS" for r in summary.rows)
    log(f"[ntc] overall {verdict(passed)}")
    files = []
    if out_dir:
        tag = stamp()
        files += summary.save(out_dir, f"ntc_emulation_{tag}")
        files += trace.save(out_dir, f"ntc_emulation_trace_{tag}")
        series = {}
        for phase in dict.fromkeys(trace.column("phase")):
            rows = [r for r in trace.rows if r["phase"] == phase]
            series[phase] = ([r["emulated_c"] for r in rows], [r["active"] for r in rows])
        p = line_plot(series, os.path.join(out_dir, f"ntc_emulation_{tag}.png"),
                      "DUT state vs emulated NTC temperature", "Emulated temperature (degC)",
                      "Active (1) / stopped (0)",
                      hlines=[], passed=passed)
        if p:
            files.append(p)
    return {"passed": passed, "summary": summary, "trace": trace, "files": files}
