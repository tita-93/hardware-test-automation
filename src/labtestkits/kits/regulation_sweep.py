"""
regulation_sweep.py  (Kit 3: Line and load regulation sweep)

Classic power path test for regulators, chargers, DC/DC and LDOs:
  * steps the INPUT voltage over a range, at several LOAD currents
  * waits, then averages N output readings (steady state)
  * reports line regulation, load regulation, dropout and min/max Vout

Definitions (the common datasheet ones):
  line regulation % = (Vout_max - Vout_min) / Vout_nominal * 100   over the
                      in-spec input range, at each load
  load regulation % = (Vout_noload - Vout_fullload) / Vout_fullload * 100
                      at the nominal input voltage

You provide three functions (so any PSU, load or meter works):
    set_vin(volts)       e.g. lambda v: psu.set_voltage(1, v)
    set_load(amps)       e.g. lambda i: smu.source_current(-i, voltage_limit=6)
    read_vout() -> V     e.g. lambda: daq.measure_dc_voltage(101)[0]
"""
from __future__ import annotations

import os
import statistics
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Sequence

from ..core.clock import RealClock
from ..core.plots import line_plot
from ..core.results import ResultTable, stamp, verdict


def frange(start: float, stop: float, step: float):
    n = int(round((stop - start) / step))
    return [round(start + i * step, 6) for i in range(n + 1)]


@dataclass
class RegulationConfig:
    vin_points: Sequence[float] = tuple(frange(3.0, 6.0, 0.1))
    load_points_a: Sequence[float] = (0.0001, 0.05, 0.2)
    vin_nominal: float = 5.0
    vin_spec_min: float = 4.5         # line regulation is judged inside this range
    vin_spec_max: float = 5.5
    vout_nominal: float = 3.3
    vout_tolerance_pct: float = 3.0   # Vout must stay within +/- this, in spec range
    line_reg_limit_pct: float = 1.0
    load_reg_limit_pct: float = 2.0
    settle_s: float = 0.2
    samples: int = 5
    sample_interval_s: float = 0.02


def run_regulation_sweep(set_vin: Callable[[float], None], set_load: Callable[[float], None],
                         read_vout: Callable[[], float], cfg: RegulationConfig,
                         out_dir: Optional[str] = "results", clock=None,
                         log: Callable[[str], None] = print) -> Dict:
    clock = clock or RealClock()
    table = ResultTable("regulation_sweep")
    try:
        for load in cfg.load_points_a:
            set_load(load)
            log(f"[regulation] load {load*1000:.1f} mA")
            for vin in cfg.vin_points:
                set_vin(vin)
                clock.sleep(cfg.settle_s)
                vals = []
                for _ in range(cfg.samples):
                    vals.append(read_vout())
                    clock.sleep(cfg.sample_interval_s)
                table.add(load_a=load, vin_v=vin, vout_v=round(statistics.mean(vals), 5),
                          vout_ripple_v=round(max(vals) - min(vals), 5))
    finally:
        try:
            set_load(0.0)
        except Exception:
            pass

    summary = ResultTable("regulation_summary")
    lo_band = cfg.vout_nominal * (1 - cfg.vout_tolerance_pct / 100)
    hi_band = cfg.vout_nominal * (1 + cfg.vout_tolerance_pct / 100)

    def at(load, vin):
        return next(r["vout_v"] for r in table.rows
                    if r["load_a"] == load and abs(r["vin_v"] - vin) < 1e-6)

    nominal_vin = min(cfg.vin_points, key=lambda v: abs(v - cfg.vin_nominal))
    for load in cfg.load_points_a:
        spec = [r["vout_v"] for r in table.rows
                if r["load_a"] == load and cfg.vin_spec_min <= r["vin_v"] <= cfg.vin_spec_max]
        line_reg = (max(spec) - min(spec)) / cfg.vout_nominal * 100
        in_band = all(lo_band <= v <= hi_band for v in spec)
        # dropout: lowest Vin where Vout is still within the band
        ok_vins = [r["vin_v"] for r in table.rows if r["load_a"] == load and lo_band <= r["vout_v"] <= hi_band]
        summary.add(metric="line_regulation_pct", load_a=load, value=round(line_reg, 4),
                    limit=cfg.line_reg_limit_pct,
                    result=verdict(line_reg <= cfg.line_reg_limit_pct and in_band))
        summary.add(metric="min_vin_in_regulation_v", load_a=load,
                    value=min(ok_vins) if ok_vins else None, limit=cfg.vin_spec_min,
                    result=verdict(bool(ok_vins) and min(ok_vins) <= cfg.vin_spec_min))
    v_light = at(min(cfg.load_points_a), nominal_vin)
    v_full = at(max(cfg.load_points_a), nominal_vin)
    load_reg = (v_light - v_full) / v_full * 100
    summary.add(metric="load_regulation_pct", load_a=max(cfg.load_points_a), value=round(load_reg, 4),
                limit=cfg.load_reg_limit_pct, result=verdict(abs(load_reg) <= cfg.load_reg_limit_pct))
    passed = all(r["result"] == "PASS" for r in summary.rows)
    for r in summary.rows:
        log(f"   {r['metric']:<26} load {r['load_a']*1000:7.1f} mA  value {r['value']}  "
            f"limit {r['limit']}  {r['result']}")
    log(f"[regulation] overall {verdict(passed)}")

    files = []
    if out_dir:
        tag = stamp()
        files += table.save(out_dir, f"regulation_sweep_{tag}")
        files += summary.save(out_dir, f"regulation_summary_{tag}")
        series = {f"{l*1000:g} mA": ([r["vin_v"] for r in table.rows if r["load_a"] == l],
                                     [r["vout_v"] for r in table.rows if r["load_a"] == l])
                  for l in cfg.load_points_a}
        p = line_plot(series, os.path.join(out_dir, f"regulation_vout_vs_vin_{tag}.png"),
                      "Output voltage vs input voltage", "Vin (V)", "Vout (V)",
                      hlines=[(hi_band, f"+{cfg.vout_tolerance_pct}%"),
                              (lo_band, f"-{cfg.vout_tolerance_pct}%")],
                      passed=passed, markers=False)
        if p:
            files.append(p)
    return {"passed": passed, "table": table, "summary": summary, "files": files}
