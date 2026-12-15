"""Kit 2 on real hardware: BINDER chamber + DAQ970A reference + your DUT."""
from pylabbench import DAQ970A, BinderMB2
from labtestkits import AccuracyConfig, SoakConfig, run_sensor_accuracy

# ---------------------------------------------------------------------------
# CONNECTIONS: for each instrument keep ONE line active, comment out the rest
DAQ = "USB0::0x2A8D::0x5101::MY12345678::INSTR"             # USB
# DAQ = "TCPIP0::192.168.1.52::inst0::INSTR"                # Ethernet (VXI-11)
# DAQ = "TCPIP0::192.168.1.52::5025::SOCKET"                # Ethernet (socket)
chamber = BinderMB2.ethernet("192.168.1.60")                # Ethernet (RTU over TCP)
# chamber = BinderMB2.modbus_tcp("192.168.1.60")            # Ethernet (Modbus TCP)
# chamber = BinderMB2.usb("COM5")                           # USB / RS422 adapter
# ---------------------------------------------------------------------------
REFERENCE_CH = 101          # 5 kohm thermistor taped to the DUT


def read_dut_sensor() -> float:
    """REPLACE THIS: return the temperature your DUT reports, in degC
    (serial command, I2C read, debug port, another DAQ channel...)."""
    raise NotImplementedError


with DAQ970A(DAQ) as daq, chamber:
    chamber.set_mode("manual")
    result = run_sensor_accuracy(
        chamber,
        reference=lambda: daq.measure_thermistor(REFERENCE_CH, kind=5000)[0],
        sensors={"dut_sensor": read_dut_sensor},
        soak=SoakConfig(setpoints_c=(0, 10, 25, 40, 50), tolerance_c=0.5, window_s=300),
        cfg=AccuracyConfig(limit_c=1.0, samples=10),
    )
print("PASS" if result["passed"] else "FAIL", result["files"])
