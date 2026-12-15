"""Kit 1 alone, with the simulator: plug in ANY measurement at each setpoint."""
from labtestkits import SimClock, SoakConfig, run_soak
from labtestkits.core.sim import SimChamber, SimThermalMass

clock = SimClock()
chamber = SimChamber(clock)
dut = SimThermalMass(chamber)


def measure(setpoint, ref_c):
    # Put your own measurement here: current consumption, frequency, Vout...
    return {"my_measurement": round(ref_c * 0.01 + 1.0, 4)}


res = run_soak(chamber, SoakConfig(setpoints_c=(-10, 25, 60)), reference=dut.read,
               on_stable=measure, clock=clock)
for row in res.summary.rows:
    print(row)
