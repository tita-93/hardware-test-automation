"""
demos.py
Runs every kit against the simulators, so you can see exactly what each test
does and what it produces before connecting any hardware.

    labtestkits demo all
    labtestkits demo accuracy
"""
from __future__ import annotations

import random
from typing import Callable, Dict

from .core.clock import SimClock
from .core.sim import (SimChamber, SimNtcCharger, SimRegulator, SimResistor,
                       SimTemperatureSensor, SimThermalMass)
from .kits.capability import run_capability
from .kits.ntc_emulation import NtcEmulationConfig, run_ntc_emulation
from .kits.regulation_sweep import RegulationConfig, run_regulation_sweep
from .kits.sensor_accuracy import AccuracyConfig, run_sensor_accuracy
from .kits.temp_soak import SoakConfig


def demo_accuracy(out_dir="results", log=print, setpoints=(0, 10, 25, 40, 50),
                  limit_c=1.0) -> Dict:
    clock = SimClock()
    chamber = SimChamber(clock, start_c=22.0, tau_s=400)
    dut_body = SimThermalMass(chamber, tau_s=250)
    sensors = {
        "sensor_A": SimTemperatureSensor(dut_body, offset_c=0.2, gain=1.000, seed=11).read,
        "sensor_B": SimTemperatureSensor(dut_body, offset_c=-0.3, gain=1.010, seed=12).read,
        "sensor_C": SimTemperatureSensor(dut_body, offset_c=0.4, gain=1.035, seed=13).read,
    }
    soak = SoakConfig(setpoints_c=tuple(setpoints), tolerance_c=0.5, max_spread_c=0.3,
                      window_s=300, poll_s=10)
    return run_sensor_accuracy(chamber, dut_body.read, sensors, soak,
                               AccuracyConfig(limit_c=limit_c, samples=10),
                               out_dir=out_dir, clock=clock, log=log)


def demo_regulation(out_dir="results", log=print, **cfg) -> Dict:
    dut = SimRegulator(vout_nom=3.3, dropout_v=0.25, r_out_ohm=0.05)
    return run_regulation_sweep(dut.set_input_voltage, dut.set_load_current,
                                dut.read_output_voltage, RegulationConfig(**cfg),
                                out_dir=out_dir, clock=SimClock(), log=log)


def demo_capability(out_dir="results", log=print) -> Dict:
    rng = random.Random(7)
    values = [round(rng.gauss(32.0, 2.2), 3) for _ in range(120)]  # e.g. contact resistance
    return run_capability(values, lsl=20.0, usl=45.0, name="contact_resistance",
                          unit="mohm", out_dir=out_dir, log=log)


def demo_ntc(out_dir="results", log=print, **cfg) -> Dict:
    res = SimResistor()
    dut = SimNtcCharger(res, cold_off_c=0.0, hot_off_c=45.0, hysteresis_c=3.0)
    return run_ntc_emulation(res.set_resistance, lambda: dut.read_charge_current() > 0.05,
                             NtcEmulationConfig(**cfg), out_dir=out_dir, clock=SimClock(), log=log)


DEMOS: Dict[str, Callable[..., Dict]] = {
    "accuracy": demo_accuracy,
    "regulation": demo_regulation,
    "capability": demo_capability,
    "ntc": demo_ntc,
}
