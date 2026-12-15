"""Kit 3 on real hardware: E36312A feeds the DUT, B2910BL sinks the load
current, DAQ970A measures Vout at the DUT output (Kelvin point)."""
from pylabbench import B2900, DAQ970A, E36300
from labtestkits import RegulationConfig, run_regulation_sweep

# ---------------------------------------------------------------------------
# CONNECTIONS: for each instrument keep ONE line active, comment out the rest
PSU = "USB0::0x2A8D::0x1102::MY12345678::INSTR"             # USB
# PSU = "TCPIP0::192.168.1.51::5025::SOCKET"                # Ethernet
SMU = "USB0::0x2A8D::0x9601::MY12345678::INSTR"             # USB
# SMU = "TCPIP0::192.168.1.53::5025::SOCKET"                # Ethernet
DAQ = "USB0::0x2A8D::0x5101::MY12345678::INSTR"             # USB
# DAQ = "TCPIP0::192.168.1.52::5025::SOCKET"                # Ethernet
# ---------------------------------------------------------------------------
PSU_CH, VOUT_CH = 1, 101

with E36300(PSU) as psu, B2900(SMU) as smu, DAQ970A(DAQ) as daq:
    psu.apply(PSU_CH, 5.0, 1.0)
    psu.output(PSU_CH, True)
    smu.source_current(0.0, voltage_limit=6.0)
    smu.output(True)
    result = run_regulation_sweep(
        set_vin=lambda v: psu.set_voltage(PSU_CH, v),
        set_load=lambda i: smu.set_level(-i),           # negative = SMU sinks current
        read_vout=lambda: daq.measure_dc_voltage(VOUT_CH)[0],
        cfg=RegulationConfig(vout_nominal=3.3, vin_spec_min=4.5, vin_spec_max=5.5),
    )
print("PASS" if result["passed"] else "FAIL", result["files"])
