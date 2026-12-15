"""Kit 5 on real hardware: a programmable resistor replaces the battery NTC,
an SMU acting as the battery tells us if the charger is charging."""
from pylabbench import B2900
from labtestkits import NtcEmulationConfig, run_ntc_emulation

# ---------------------------------------------------------------------------
# CONNECTIONS: keep ONE line active, comment out the rest
SMU = "USB0::0x2A8D::0x9601::MY12345678::INSTR"             # USB
# SMU = "TCPIP0::192.168.1.53::5025::SOCKET"                # Ethernet
# ---------------------------------------------------------------------------


def set_resistance(ohm: float) -> None:
    """REPLACE THIS with your programmable resistor / decade box command."""
    raise NotImplementedError


with B2900(SMU) as smu:
    smu.source_voltage(3.7, current_limit=1.0)     # SMU behaves like a 3.7 V battery
    smu.output(True)
    result = run_ntc_emulation(
        set_resistance,
        is_active=lambda: smu.measure_current() < -0.010,   # >10 mA flowing INTO the SMU
        cfg=NtcEmulationConfig(r25_ohm=10_000, beta_k=3435,
                               hot_expected_c=45, cold_expected_c=0, tolerance_c=2),
    )
print("PASS" if result["passed"] else "FAIL", result["files"])
