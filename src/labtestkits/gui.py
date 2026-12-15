"""
gui.py
Graphical launcher for lab-testkits.

    labtestkits gui        (or: python -m labtestkits gui)

* Pick a test, adjust the main settings, press Run.
* Simulation mode runs the test against built-in models, so you can see the
  flow and the outputs with no hardware.
* Capability also works on REAL data: load any CSV and choose a column.
* Results appear as a PASS/FAIL banner, a results table, the plots and the
  log. All files are saved to the output folder (CSV, Excel, PNG).

Real hardware tests are run from Python scripts (see examples/), because
every bench is wired differently.
"""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List

from .demos import demo_accuracy, demo_ntc, demo_regulation
from .kits.capability import read_column, run_capability
from .kits.regulation_sweep import frange

KITS = {
    "Sensor accuracy": "Chamber steps, stability wait, DUT sensors vs reference.",
    "Line / load regulation": "Input voltage sweep at several loads, Vout regulation.",
    "Process capability": "Cp / Cpk / Pp / Ppk from measurements (CSV or demo data).",
    "NTC protection": "Emulated NTC finds hot/cold cut-off and hysteresis.",
}

FIELDS = {
    "Sensor accuracy": [("Setpoints (degC)", "0, 10, 25, 40, 50"), ("Limit +/- (degC)", "1.0")],
    "Line / load regulation": [("Vin start (V)", "3.0"), ("Vin stop (V)", "6.0"),
                               ("Vin step (V)", "0.1"), ("Loads (mA)", "0.1, 50, 200"),
                               ("Vout nominal (V)", "3.3")],
    "Process capability": [("CSV file (empty = demo data)", ""), ("Column", "value"),
                           ("LSL", "20"), ("USL", "45"), ("Target Ppk", "1.33")],
    "NTC protection": [("NTC R25 (ohm)", "10000"), ("Beta (K)", "3435"),
                       ("Hot cut-off expected (degC)", "45"),
                       ("Cold cut-off expected (degC)", "0"), ("Tolerance (degC)", "2")],
}


def _floats(text: str) -> List[float]:
    return [float(x) for x in text.replace(";", ",").split(",") if x.strip()]


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("lab-testkits")
        self.geometry("1180x720")
        self.minsize(980, 600)
        self.q: "queue.Queue" = queue.Queue()
        self.images: List[str] = []
        self.img_index = 0
        self._photo = None
        self.entries: Dict[str, tk.Entry] = {}
        self._style()
        self._build()
        self._select_kit()
        self.after(100, self._drain)

    # ---------------------------------------------------------------- UI
    def _style(self) -> None:
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("Title.TLabel", font=("Segoe UI", 15, "bold"))
        s.configure("Hint.TLabel", foreground="#555")
        s.configure("Run.TButton", font=("Segoe UI", 11, "bold"), padding=8)

    def _build(self) -> None:
        left = ttk.Frame(self, padding=12)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="lab-testkits", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left, text="Hardware verification tests", style="Hint.TLabel").pack(anchor="w", pady=(0, 10))

        ttk.Label(left, text="Test").pack(anchor="w")
        self.kit = tk.StringVar(value=list(KITS)[0])
        for name in KITS:
            ttk.Radiobutton(left, text=name, value=name, variable=self.kit,
                            command=self._select_kit).pack(anchor="w")
        self.desc = ttk.Label(left, wraplength=270, style="Hint.TLabel")
        self.desc.pack(anchor="w", pady=(6, 10))

        self.mode = tk.StringVar(value="Simulation")
        mf = ttk.Frame(left)
        mf.pack(anchor="w", pady=(0, 8))
        ttk.Label(mf, text="Mode: ").pack(side="left")
        ttk.Label(mf, text="Simulation (no hardware)", foreground="#1565c0").pack(side="left")

        self.params = ttk.LabelFrame(left, text="Settings", padding=8)
        self.params.pack(fill="x")

        of = ttk.Frame(left)
        of.pack(fill="x", pady=(10, 0))
        ttk.Label(of, text="Output folder").pack(anchor="w")
        self.out = tk.StringVar(value=os.path.abspath("results"))
        ttk.Entry(of, textvariable=self.out, width=34).pack(side="left")
        ttk.Button(of, text="...", width=3, command=self._pick_out).pack(side="left", padx=2)

        self.run_btn = ttk.Button(left, text="Run test", style="Run.TButton", command=self._run)
        self.run_btn.pack(fill="x", pady=(14, 4))
        self.progress = ttk.Progressbar(left, mode="indeterminate")
        self.progress.pack(fill="x")

        right = ttk.Frame(self, padding=(0, 12, 12, 12))
        right.pack(side="left", fill="both", expand=True)
        self.banner = tk.Label(right, text="Ready", font=("Segoe UI", 16, "bold"),
                               bg="#e0e0e0", fg="#333", pady=8)
        self.banner.pack(fill="x")
        nb = ttk.Notebook(right)
        nb.pack(fill="both", expand=True, pady=(8, 0))
        self.nb = nb

        # Plots tab
        pf = ttk.Frame(nb)
        nb.add(pf, text="Plots")
        bar = ttk.Frame(pf)
        bar.pack(fill="x")
        ttk.Button(bar, text="< Prev", command=lambda: self._show_img(-1)).pack(side="left")
        ttk.Button(bar, text="Next >", command=lambda: self._show_img(+1)).pack(side="left", padx=4)
        self.img_label = ttk.Label(bar, text="")
        self.img_label.pack(side="left", padx=8)
        self.canvas = tk.Label(pf, bg="white")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._show_img(0))

        # Results tab
        tf = ttk.Frame(nb)
        nb.add(tf, text="Results table")
        self.tree = ttk.Treeview(tf, show="headings")
        ysb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ysb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="left", fill="y")
        self.tree.tag_configure("PASS", background="#e8f5e9")
        self.tree.tag_configure("FAIL", background="#ffebee")

        # Log tab
        lf = ttk.Frame(nb)
        nb.add(lf, text="Log")
        self.log = tk.Text(lf, font=("Consolas", 10), wrap="none", bg="#1e1e1e", fg="#d4d4d4")
        self.log.pack(fill="both", expand=True)

        # Files tab
        ff = ttk.Frame(nb)
        nb.add(ff, text="Saved files")
        self.files = tk.Listbox(ff, font=("Consolas", 10))
        self.files.pack(fill="both", expand=True)
        self.files.bind("<Double-Button-1>", self._open_file)

    def _select_kit(self) -> None:
        name = self.kit.get()
        self.desc.configure(text=KITS[name])
        for w in self.params.winfo_children():
            w.destroy()
        self.entries.clear()
        for row, (label, default) in enumerate(FIELDS[name]):
            ttk.Label(self.params, text=label).grid(row=row, column=0, sticky="w", pady=2)
            e = ttk.Entry(self.params, width=18)
            e.insert(0, default)
            e.grid(row=row, column=1, sticky="ew", padx=(6, 0))
            self.entries[label] = e
            if label.startswith("CSV file"):
                ttk.Button(self.params, text="...", width=3,
                           command=lambda e=e: self._pick_csv(e)).grid(row=row, column=2, padx=2)

    def _pick_out(self) -> None:
        d = filedialog.askdirectory()
        if d:
            self.out.set(d)

    def _pick_csv(self, entry) -> None:
        f = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("All", "*.*")])
        if f:
            entry.delete(0, "end")
            entry.insert(0, f)

    def _open_file(self, _event) -> None:
        sel = self.files.curselection()
        if not sel:
            return
        path = self.files.get(sel[0])
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                import subprocess
                subprocess.Popen(["xdg-open" if os.uname().sysname != "Darwin" else "open", path])
        except Exception as exc:
            messagebox.showerror("Open file", str(exc))

    # ---------------------------------------------------------------- run
    def _v(self, label: str) -> str:
        return self.entries[label].get().strip()

    def _job(self):
        name, out = self.kit.get(), self.out.get()
        log = lambda msg: self.q.put(("log", msg))
        if name == "Sensor accuracy":
            return demo_accuracy(out, log, setpoints=_floats(self._v("Setpoints (degC)")),
                                 limit_c=float(self._v("Limit +/- (degC)")))
        if name == "Line / load regulation":
            vins = frange(float(self._v("Vin start (V)")), float(self._v("Vin stop (V)")),
                          float(self._v("Vin step (V)")))
            loads = [x / 1000 for x in _floats(self._v("Loads (mA)"))]
            return demo_regulation(out, log, vin_points=vins, load_points_a=loads,
                                   vout_nominal=float(self._v("Vout nominal (V)")))
        if name == "Process capability":
            path = self._v("CSV file (empty = demo data)")
            lsl = float(self._v("LSL")) if self._v("LSL") else None
            usl = float(self._v("USL")) if self._v("USL") else None
            if path:
                vals = read_column(path, self._v("Column"))
                col = self._v("Column")
            else:
                import random
                rng = random.Random(7)
                vals, col = [round(rng.gauss(32.0, 2.2), 3) for _ in range(120)], "demo_value"
            return run_capability(vals, lsl, usl, float(self._v("Target Ppk")), name=col,
                                  out_dir=out, log=log)
        if name == "NTC protection":
            return demo_ntc(out, log, r25_ohm=float(self._v("NTC R25 (ohm)")),
                            beta_k=float(self._v("Beta (K)")),
                            hot_expected_c=float(self._v("Hot cut-off expected (degC)")),
                            cold_expected_c=float(self._v("Cold cut-off expected (degC)")),
                            tolerance_c=float(self._v("Tolerance (degC)")))
        raise ValueError(name)

    def _run(self) -> None:
        self.run_btn.state(["disabled"])
        self.progress.start(12)
        self.banner.configure(text="Running...", bg="#fff3cd", fg="#7a5b00")
        self.log.delete("1.0", "end")

        def worker():
            try:
                self.q.put(("done", self._job()))
            except Exception as exc:
                self.q.put(("error", exc))

        threading.Thread(target=worker, daemon=True).start()

    def _drain(self) -> None:
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self.log.insert("end", payload + "\n")
                    self.log.see("end")
                elif kind == "done":
                    self._finish(payload)
                elif kind == "error":
                    self.progress.stop()
                    self.run_btn.state(["!disabled"])
                    self.banner.configure(text=f"Error: {payload}", bg="#ffebee", fg="#c62828")
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def _finish(self, res: Dict) -> None:
        self.progress.stop()
        self.run_btn.state(["!disabled"])
        ok = res["passed"]
        self.banner.configure(text=f"{self.kit.get()}:  {'PASS' if ok else 'FAIL'}",
                              bg="#2e7d32" if ok else "#c62828", fg="white")
        table = res.get("summary") or res["table"]
        self._fill_table(table.rows)
        self.files.delete(0, "end")
        for f in res["files"]:
            self.files.insert("end", os.path.abspath(f))
        self.images = [f for f in res["files"] if f.endswith(".png")]
        self.img_index = 0
        self._show_img(0)
        self.nb.select(0)

    def _fill_table(self, rows: List[Dict]) -> None:
        self.tree.delete(*self.tree.get_children())
        cols: List[str] = []
        for r in rows:
            cols += [k for k in r if k not in cols]
        self.tree["columns"] = cols
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=max(80, len(c) * 8), anchor="center")
        for r in rows:
            self.tree.insert("", "end", values=[r.get(c, "") for c in cols],
                             tags=(r.get("result", ""),))

    def _show_img(self, step: int) -> None:
        if not self.images:
            return
        self.img_index = (self.img_index + step) % len(self.images)
        path = self.images[self.img_index]
        self.img_label.configure(text=f"{self.img_index + 1}/{len(self.images)}  {os.path.basename(path)}")
        w = max(200, self.canvas.winfo_width() - 10)
        h = max(150, self.canvas.winfo_height() - 10)
        try:
            from PIL import Image, ImageTk
            im = Image.open(path)
            im.thumbnail((w, h))
            self._photo = ImageTk.PhotoImage(im)
        except ImportError:
            ph = tk.PhotoImage(file=path)
            factor = max(1, int(max(ph.width() / w, ph.height() / h) + 0.999))
            self._photo = ph.subsample(factor)
        self.canvas.configure(image=self._photo)


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
