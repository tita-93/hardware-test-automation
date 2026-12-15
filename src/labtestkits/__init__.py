"""lab-testkits: ready made hardware verification tests. See README."""
from .core import RealClock, ResultTable, SimClock, StabilityDetector, adaptive_interval
from .kits import (AccuracyConfig, NtcEmulationConfig, RegulationConfig, SoakConfig,
                   capability, run_capability, run_ntc_emulation, run_regulation_sweep,
                   run_sensor_accuracy, run_soak)

__version__ = "0.1.0"
