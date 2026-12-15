"""
capability.py  (Kit 4: Process capability, Cp / Cpk / Pp / Ppk)

Takes a list of measurements and spec limits and tells you if the process
is capable. Use it on any production or verification data: contact
resistance, output voltage, current consumption, timing...

    Pp  = (USL - LSL) / (6 * s_overall)
    Ppk = min(USL - mean, mean - LSL) / (3 * s_overall)
    Cp, Cpk : same, but with the short term (within) sigma estimated from
              the average moving range: sigma_within = MRbar / 1.128

With only one limit, the one sided index is used (Ppk = Ppu or Ppl).
Typical targets: >= 1.33 capable, >= 1.67 for critical characteristics.

CLI:
    labtestkits capability data.csv --column resistance_mohm --usl 50
"""
from __future__ import annotations

import csv
import math
import os
import statistics
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from ..core.plots import histogram
from ..core.results import ResultTable, stamp, verdict

D2_N2 = 1.128  # control chart constant for moving range of 2


@dataclass
class CapabilityResult:
    n: int
    mean: float
    std_overall: float
    std_within: float
    lsl: Optional[float]
    usl: Optional[float]
    cp: Optional[float]
    cpk: float
    pp: Optional[float]
    ppk: float
    target: float
    out_of_spec: int

    @property
    def passed(self) -> bool:
        return self.ppk >= self.target and self.out_of_spec == 0

    def as_dict(self) -> Dict:
        r = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in self.__dict__.items()}
        r["result"] = verdict(self.passed)
        return r


def _index(mean: float, sigma: float, lsl, usl):
    if sigma <= 0:
        return (math.inf if (lsl is not None and usl is not None) else None), math.inf
    both = (usl - lsl) / (6 * sigma) if (lsl is not None and usl is not None) else None
    sides = []
    if usl is not None:
        sides.append((usl - mean) / (3 * sigma))
    if lsl is not None:
        sides.append((mean - lsl) / (3 * sigma))
    return both, min(sides)


def capability(values: Sequence[float], lsl: Optional[float] = None, usl: Optional[float] = None,
               target_index: float = 1.33) -> CapabilityResult:
    vals = [float(v) for v in values]
    if len(vals) < 2:
        raise ValueError("need at least 2 values")
    if lsl is None and usl is None:
        raise ValueError("give at least one spec limit (lsl or usl)")
    mean = statistics.mean(vals)
    s_overall = statistics.stdev(vals)
    mr = [abs(b - a) for a, b in zip(vals, vals[1:])]
    s_within = statistics.mean(mr) / D2_N2 if mr else s_overall
    cp, cpk = _index(mean, s_within, lsl, usl)
    pp, ppk = _index(mean, s_overall, lsl, usl)
    oos = sum(1 for v in vals if (lsl is not None and v < lsl) or (usl is not None and v > usl))
    return CapabilityResult(len(vals), mean, s_overall, s_within, lsl, usl,
                            cp, cpk, pp, ppk, target_index, oos)


def read_column(path: str, column: str) -> List[float]:
    with open(path, newline="") as f:
        out = []
        for row in csv.DictReader(f):
            cell = (row.get(column) or "").strip()
            if cell:
                out.append(float(cell))
    return out


def run_capability(values: Sequence[float], lsl=None, usl=None, target_index: float = 1.33,
                   name: str = "value", unit: str = "", out_dir: Optional[str] = "results",
                   log=print) -> Dict:
    res = capability(values, lsl, usl, target_index)
    table = ResultTable("capability")
    table.add(characteristic=name, unit=unit, **res.as_dict())
    log(f"[capability] {name}: n={res.n} mean={res.mean:.4g} s={res.std_overall:.4g} "
        f"Pp={res.pp if res.pp is None else round(res.pp, 2)} Ppk={res.ppk:.2f} "
        f"Cpk={res.cpk:.2f} out of spec={res.out_of_spec}  {verdict(res.passed)}")
    files = []
    if out_dir:
        tag = stamp()
        files += table.save(out_dir, f"capability_{name}_{tag}")
        p = histogram(list(values), os.path.join(out_dir, f"capability_{name}_{tag}.png"),
                      f"{name}: Ppk {res.ppk:.2f}  Cpk {res.cpk:.2f}  (target {target_index})",
                      f"{name} {unit}".strip(), lsl, usl, res.passed)
        if p:
            files.append(p)
    return {"passed": res.passed, "result": res, "table": table, "files": files}
