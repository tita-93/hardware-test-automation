"""
sim.py
Simple physical models of lab instruments and DUTs. They let anyone run every
kit with no hardware (`labtestkits demo all`) and power the unit tests.

All models use the same Clock, so a SimClock makes long tests instant.
"""
from __future__ import annotations

import math
import random
from typing import Optional

from .ntc import ntc_temperature_c


class SimChamber:
    """First order thermal chamber: air moves toward the setpoint with time
    constant tau_s. API matches pylabbench.BinderMB2."""

    def __init__(self, clock, start_c: float = 22.0, tau_s: float = 400.0,
                 noise_c: float = 0.03, seed: Optional[int] = 1) -> None:
        self.clock = clock
        self.air = start_c
        self.setpoint = start_c
        self.tau_s = tau_s
        self.noise_c = noise_c
        self._t = clock.now()
        self._rng = random.Random(seed)

    def _update(self) -> None:
        now = self.clock.now()
        dt = now - self._t
        if dt > 0:
            self.air = self.setpoint + (self.air - self.setpoint) * math.exp(-dt / self.tau_s)
            self._t = now

    def set_mode(self, mode: str) -> None:
        pass

    def set_temperature(self, celsius: float) -> None:
        self._update()
        self.setpoint = celsius

    def read_temperature(self) -> float:
        self._update()
        return self.air + self._rng.gauss(0, self.noise_c)


class SimThermalMass:
    """Something inside the chamber (a DUT, a battery) that lags the air.
    read() is its true temperature, which a reference sensor would measure."""

    def __init__(self, chamber: SimChamber, tau_s: float = 250.0,
                 noise_c: float = 0.02, seed: Optional[int] = 2) -> None:
        self.chamber = chamber
        self.clock = chamber.clock
        self.temp = chamber.air
        self.tau_s = tau_s
        self.noise_c = noise_c
        self._t = self.clock.now()
        self._rng = random.Random(seed)

    def true_temperature(self) -> float:
        now = self.clock.now()
        dt = now - self._t
        if dt > 0:
            self.chamber._update()
            air = self.chamber.air
            self.temp = air + (self.temp - air) * math.exp(-dt / self.tau_s)
            self._t = now
        return self.temp

    def read(self) -> float:
        return self.true_temperature() + self._rng.gauss(0, self.noise_c)


class SimTemperatureSensor:
    """A DUT sensor with an offset, a gain error and noise."""

    def __init__(self, body: SimThermalMass, offset_c: float = 0.0, gain: float = 1.0,
                 noise_c: float = 0.05, seed: Optional[int] = 3) -> None:
        self.body, self.offset_c, self.gain, self.noise_c = body, offset_c, gain, noise_c
        self._rng = random.Random(seed)

    def read(self) -> float:
        t = self.body.true_temperature()
        return 25.0 + (t - 25.0) * self.gain + self.offset_c + self._rng.gauss(0, self.noise_c)


class SimRegulator:
    """A linear regulator DUT with dropout, line and load regulation.
    Wire a SimPSU to its input and a load current to its output."""

    def __init__(self, vout_nom: float = 3.3, dropout_v: float = 0.25,
                 line_reg_v_per_v: float = 0.002, r_out_ohm: float = 0.05,
                 noise_v: float = 0.0005, seed: Optional[int] = 4) -> None:
        self.vout_nom, self.dropout_v = vout_nom, dropout_v
        self.line_reg, self.r_out = line_reg_v_per_v, r_out_ohm
        self.noise_v = noise_v
        self.vin = 0.0
        self.iload = 0.0
        self._rng = random.Random(seed)

    def set_input_voltage(self, volts: float) -> None:
        self.vin = volts

    def set_load_current(self, amps: float) -> None:
        self.iload = amps

    def read_output_voltage(self) -> float:
        regulated = self.vout_nom + self.line_reg * (self.vin - 5.0) - self.r_out * self.iload
        headroom = self.vin - self.dropout_v - self.r_out * self.iload
        v = max(0.0, min(regulated, headroom))
        return v + self._rng.gauss(0, self.noise_v)


class SimResistor:
    """Programmable resistor (decade box or resistor module)."""

    def __init__(self) -> None:
        self.ohm = 10_000.0

    def set_resistance(self, ohm: float) -> None:
        self.ohm = float(ohm)


class SimNtcCharger:
    """A charger that reads an NTC and stops charging outside a temperature
    window, with hysteresis. Reads its NTC from a SimResistor."""

    def __init__(self, resistor: SimResistor, r25: float = 10_000, beta: float = 3435,
                 cold_off_c: float = 0.0, hot_off_c: float = 45.0,
                 hysteresis_c: float = 3.0, charge_current_a: float = 0.5) -> None:
        self.resistor = resistor
        self.r25, self.beta = r25, beta
        self.cold_off, self.hot_off, self.hyst = cold_off_c, hot_off_c, hysteresis_c
        self.i_charge = charge_current_a
        self.charging = True

    def _update(self) -> None:
        t = ntc_temperature_c(self.resistor.ohm, self.r25, self.beta)
        if self.charging and (t >= self.hot_off or t <= self.cold_off):
            self.charging = False
        elif not self.charging and (self.cold_off + self.hyst) <= t <= (self.hot_off - self.hyst):
            self.charging = True

    def read_charge_current(self) -> float:
        self._update()
        return self.i_charge if self.charging else 0.0
