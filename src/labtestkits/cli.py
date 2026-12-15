"""
cli.py
    labtestkits demo all                    run every kit on simulators
    labtestkits demo accuracy|regulation|capability|ntc
    labtestkits capability data.csv --column R --lsl 20 --usl 45
    labtestkits gui                         open the graphical launcher
"""
from __future__ import annotations

import argparse
import sys

from .demos import DEMOS
from .kits.capability import read_column, run_capability


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="labtestkits", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run kits against built-in simulators")
    d.add_argument("kit", choices=["all", *DEMOS])
    d.add_argument("--out", default="results")

    c = sub.add_parser("capability", help="Cp/Cpk/Pp/Ppk from a CSV column")
    c.add_argument("csv")
    c.add_argument("--column", required=True)
    c.add_argument("--lsl", type=float)
    c.add_argument("--usl", type=float)
    c.add_argument("--target", type=float, default=1.33)
    c.add_argument("--unit", default="")
    c.add_argument("--out", default="results")

    sub.add_parser("gui", help="open the graphical launcher")

    a = p.parse_args(argv)
    if a.cmd == "demo":
        names = list(DEMOS) if a.kit == "all" else [a.kit]
        ok = True
        for n in names:
            print(f"\n=== {n} ===")
            res = DEMOS[n](out_dir=a.out)
            ok &= res["passed"]
            for f in res["files"]:
                print("  saved", f)
        return 0 if ok else 1
    if a.cmd == "capability":
        vals = read_column(a.csv, a.column)
        res = run_capability(vals, a.lsl, a.usl, a.target, name=a.column, unit=a.unit, out_dir=a.out)
        for f in res["files"]:
            print("  saved", f)
        return 0 if res["passed"] else 1
    if a.cmd == "gui":
        from .gui import main as gui_main
        gui_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
