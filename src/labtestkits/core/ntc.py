"""
ntc.py
NTC thermistor conversions (Beta model). Use the R25 and B value from your
thermistor datasheet, e.g. 10 kohm with B25/85 = 3435 K.
"""
from __future__ import annotations

import math

T0_K = 298.15  # 25 degC


def ntc_resistance_ohm(temp_c: float, r25: float, beta: float) -> float:
    """Temperature -> resistance. R = R25 * exp(B * (1/T - 1/T0))."""
    t_k = temp_c + 273.15
    return r25 * math.exp(beta * (1.0 / t_k - 1.0 / T0_K))


def ntc_temperature_c(resistance_ohm: float, r25: float, beta: float) -> float:
    """Resistance -> temperature. 1/T = 1/T0 + ln(R/R25)/B."""
    if resistance_ohm <= 0:
        raise ValueError("resistance must be positive")
    return 1.0 / (1.0 / T0_K + math.log(resistance_ohm / r25) / beta) - 273.15
