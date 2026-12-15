# hardware-test-automation

**Ready made hardware verification tests for the lab.** Python package: `labtestkits`.
Temperature soak, sensor accuracy, line/load regulation, Cpk/Ppk and thermal protection testing, each with plots, Excel reports and a clear PASS/FAIL verdict.

* 🖥️ **GUI included:** pick a test, press Run, see the verdict, table and plots.
* 🧪 **Built-in simulator:** try every test with **no hardware**, in seconds.
* 🔌 **Works with any instruments:** each test takes plain Python functions, so any PSU, SMU, DAQ, chamber or DUT fits. Ready-made wiring for [pylabbench](https://github.com/tita-93/Lab-instruments-) (Keysight, Keithley, BINDER) is in `examples/`.

[![tests](https://github.com/tita-93/hardware-test-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/tita-93/hardware-test-automation/actions)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

![GUI](docs/images/gui_accuracy.png)

## The test kits

| # | Kit | What it answers | Typical DUTs | Outputs |
|---|---|---|---|---|
| 1 | **Temperature soak runner** | "Run my measurement at each temperature, but only once it is really stable." | Anything in a chamber | Per-setpoint summary, full temperature trace |
| 2 | **Sensor accuracy** | "Is the DUT temperature reading within ±X °C of a reference, over the full range?" | NTC via firmware, sensor ICs, RTDs, thermocouples | Error table, error plot, temperature profile |
| 3 | **Line / load regulation** | "Does Vout stay in spec over the input range and load range? Where is dropout?" | LDOs, DC/DC, chargers, power paths | Vout vs Vin curves, regulation %, summary |
| 4 | **Process capability** | "Is this characteristic capable? What are Cp, Cpk, Pp, Ppk?" | Any measured parameter | Capability table, histogram with limits |
| 5 | **NTC thermal protection** | "At what temperature does the charger stop and restart? Is the hysteresis right?" | Chargers, BMS, thermal shutdown | Cut-off, resume and hysteresis table, state plot |

Every kit saves **CSV + Excel (PASS green / FAIL red) + PNG plots** to `results/`.

## Install

```bash
# Core + plots + Excel + GUI image support
pip install "labtestkits[plots] @ git+https://github.com/tita-93/hardware-test-automation.git"

# Also install the instrument drivers (Keysight, Keithley, BINDER)
pip install "labtestkits[all] @ git+https://github.com/tita-93/hardware-test-automation.git"
```

The GUI uses tkinter, which ships with Python on Windows and macOS. On Linux: `sudo apt install python3-tk`.

## Try it in 10 seconds (no hardware)

```bash
labtestkits gui          # graphical launcher
labtestkits demo all     # or run every kit in the terminal
```

The demos use simulated chambers, sensors, regulators and chargers. One demo sensor has a deliberate gain error, so you can see what a **FAIL** looks like.

## The GUI

| Plots tab | Results table tab |
|---|---|
| ![GUI plots](docs/images/gui_regulation.png) | ![GUI table](docs/images/gui_ntc_table.png) |

* **Left:** choose the test and adjust its main settings (setpoints, limits, ranges).
* **Banner:** big green PASS or red FAIL.
* **Tabs:** Plots (browse with Prev/Next), Results table (rows coloured by result), Log (live progress), Saved files (double click to open).
* **Process capability** also accepts **your own CSV**: pick the file and the column, set LSL/USL, then Run.

The GUI runs tests in simulation mode. Tests on real hardware run from short Python scripts (see `examples/`), because every bench is wired differently.

## Example outputs

These are the real outputs of `labtestkits demo all`.

### Kit 1 + 2: Temperature soak and sensor accuracy

The chamber steps 0 → 10 → 25 → 40 → 50 °C. At each step the test waits until the **reference sensor** (not the chamber air) stays within ±0.5 °C for 5 minutes, then averages 10 readings of each DUT sensor.

![Temperature profile](docs/images/sensor_accuracy_profile.png)
![Sensor error](docs/images/sensor_accuracy_error.png)

`sensor_accuracy_<date>.csv` (excerpt):

| setpoint_c | sensor | reference_c | dut_c | error_c | dut_std_c | limit_c | result |
|---:|---|---:|---:|---:|---:|---:|:-:|
| 0 | sensor_A | 0.225 | 0.413 | +0.189 | 0.046 | 1.0 | PASS |
| 0 | sensor_B | 0.225 | -0.327 | -0.551 | 0.046 | 1.0 | PASS |
| 40 | sensor_C | 39.77 | 40.69 | +0.91 | 0.05 | 1.0 | PASS |
| 50 | sensor_C | 49.76 | 51.04 | **+1.28** | 0.05 | 1.0 | **FAIL** |

Terminal log:
```
[soak] setpoint 50.0 degC
[soak]   stable after 31.2 min (reference 49.78 degC)
   sensor_A     dut   49.97  ref   49.76  err +0.21 degC  PASS
   sensor_B     dut   49.70  ref   49.76  err -0.06 degC  PASS
   sensor_C     dut   51.04  ref   49.76  err +1.28 degC  FAIL
[accuracy] overall FAIL
```

### Kit 3: Line and load regulation

Vin swept 3.0 → 6.0 V in 100 mV steps at 0.1, 50 and 200 mA. Dropout is clearly visible below 3.5 V.

![Regulation](docs/images/regulation_vout_vs_vin.png)

`regulation_summary_<date>.csv`:

| metric | load_a | value | limit | result |
|---|---:|---:|---:|:-:|
| line_regulation_pct | 0.0001 | 0.074 | 1.0 | PASS |
| line_regulation_pct | 0.2 | 0.049 | 1.0 | PASS |
| min_vin_in_regulation_v | 0.2 | 3.5 | 4.5 | PASS |
| load_regulation_pct | 0.2 | 0.317 | 2.0 | PASS |

### Kit 4: Process capability

120 contact resistance measurements, spec 20 to 45 mΩ.

![Capability](docs/images/capability_contact_resistance.png)

| n | mean | std_overall | cp | cpk | pp | ppk | target | out_of_spec | result |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|:-:|
| 120 | 31.93 | 2.12 | 1.98 | 1.89 | 1.96 | **1.87** | 1.33 | 0 | PASS |

From the command line, on your own data:
```bash
labtestkits capability my_data.csv --column resistance_mohm --lsl 20 --usl 45
```

### Kit 5: NTC thermal protection

A programmable resistor plays the NTC (10 kΩ, B = 3435 K). The script walks the emulated temperature up until charging stops, back down until it restarts, then does the same on the cold side.

![NTC emulation](docs/images/ntc_emulation.png)

| limit | expected_c | cutoff_c | resume_c | hysteresis_c | tolerance_c | result |
|---|---:|---:|---:|---:|---:|:-:|
| hot | 45.0 | 45.0 | 42.0 | 3.0 | 2.0 | PASS |
| cold | 0.0 | 0.0 | 3.0 | 3.0 | 2.0 | PASS |

## Use it on your bench

Each kit only needs simple functions, so it works with any instruments:

```python
from pylabbench import E36300, B2900, DAQ970A
from labtestkits import RegulationConfig, run_regulation_sweep

with E36300(PSU) as psu, B2900(SMU) as smu, DAQ970A(DAQ) as daq:
    result = run_regulation_sweep(
        set_vin=lambda v: psu.set_voltage(1, v),
        set_load=lambda i: smu.set_level(-i),            # SMU sinks the load current
        read_vout=lambda: daq.measure_dc_voltage(101)[0],
        cfg=RegulationConfig(vout_nominal=3.3),
    )
print(result["passed"], result["files"])
```

| Example | Instruments |
|---|---|
| `examples/hw_sensor_accuracy.py` | BINDER chamber, DAQ970A reference thermistor, your DUT |
| `examples/hw_regulation_sweep.py` | E36312A, B2910BL as electronic load, DAQ970A |
| `examples/hw_ntc_protection.py` | Programmable resistor, B2910BL as battery |
| `examples/capability_from_csv.py` | Your CSV data |
| `examples/simulated_custom_soak.py` | Kit 1 with your own measurement, simulated |

Each hardware example starts with a connection block. **Keep one line active and comment out the rest:**

```python
DAQ = "USB0::0x2A8D::0x5101::MY12345678::INSTR"             # USB
# DAQ = "TCPIP0::192.168.1.52::inst0::INSTR"                # Ethernet (VXI-11)
# DAQ = "TCPIP0::192.168.1.52::5025::SOCKET"                # Ethernet (socket)
```

Lines marked `REPLACE THIS` are where your DUT-specific code goes (how your device reports its temperature, which resistor you use).

## How the tests decide

| Kit | Rule |
|---|---|
| Soak | Stable when **every** reference sample in the last `window_s` is within ±`tolerance_c` of the setpoint **and** max minus min ≤ `max_spread_c`. Polls faster near the target. |
| Accuracy | Mean of N readings. `error = DUT − reference`. PASS if \|error\| ≤ `limit_c` at every setpoint. |
| Regulation | Line reg % = (Vmax − Vmin) / Vnom × 100 inside the spec Vin range. Load reg % = (V_light − V_full) / V_full × 100 at nominal Vin. Vout must stay within ±`vout_tolerance_pct`. |
| Capability | Pp/Ppk use the overall standard deviation. Cp/Cpk use the within sigma (average moving range / 1.128). One-sided indices if only one limit is given. PASS if Ppk ≥ target and nothing is out of spec. |
| NTC | Resistance from the Beta equation. Cut-off must be within ±`tolerance_c` of the expected value, and the DUT must resume on the way back. |

## Repository layout

```
hardware-test-automation/
├── src/labtestkits/
│   ├── kits/           temp_soak, sensor_accuracy, regulation_sweep, capability, ntc_emulation
│   ├── core/           stability detector, adaptive sampling, results (CSV/Excel), plots, NTC math, simulators
│   ├── gui.py          graphical launcher
│   ├── demos.py        simulated benches used by the GUI and `labtestkits demo`
│   └── cli.py
├── examples/           real hardware scripts
├── tests/              run without hardware
└── docs/images/        screenshots and example plots
```

## Safety

These tests drive real power supplies and chambers. Set current limits, OVP and chamber alarms before running unattended. The kits return the chamber to 25 °C and set the load to zero on exit, even after an error, but that does not replace hardware protection.

## Security

* Runs fully on your computer: no accounts, no telemetry, nothing uploaded.
* Exported CSV and Excel files are protected against formula injection.
* Dependabot and CodeQL check the code and its libraries automatically.

Found a security problem? See [SECURITY.md](SECURITY.md).

## License

MIT. Not affiliated with Keysight, Keithley/Tektronix or BINDER.

## Author

**[tita-93](https://github.com/tita-93)**, Hardware and System V&V Engineer.
Companion driver library: [pylabbench](https://github.com/tita-93/Lab-instruments-)
