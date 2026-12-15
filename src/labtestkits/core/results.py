"""
results.py
Collects rows of results and saves them as CSV (always) and Excel (if
openpyxl is installed). Excel output colours PASS green and FAIL red.
"""
from __future__ import annotations

import csv
import os
from datetime import datetime
from typing import Any, Dict, List, Optional


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


class ResultTable:
    def __init__(self, name: str) -> None:
        self.name = name
        self.rows: List[Dict[str, Any]] = []

    def add(self, **row: Any) -> Dict[str, Any]:
        self.rows.append(row)
        return row

    def __len__(self) -> int:
        return len(self.rows)

    @property
    def columns(self) -> List[str]:
        cols: List[str] = []
        for r in self.rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        return cols

    def column(self, key: str) -> List[Any]:
        return [r.get(key) for r in self.rows]

    def to_csv(self, path: str) -> str:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self.columns)
            w.writeheader()
            w.writerows(self.rows)
        return path

    def to_excel(self, path: str) -> Optional[str]:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            return None
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        wb = Workbook()
        ws = wb.active
        ws.title = self.name[:31]
        cols = self.columns
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
        green = PatternFill("solid", fgColor="C6EFCE")
        red = PatternFill("solid", fgColor="FFC7CE")
        for r in self.rows:
            ws.append([r.get(c) for c in cols])
            for cell in ws[ws.max_row]:
                if cell.value == "PASS":
                    cell.fill = green
                elif cell.value == "FAIL":
                    cell.fill = red
        for i, c in enumerate(cols, start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = max(10, len(str(c)) + 2)
        wb.save(path)
        return path

    def save(self, folder: str, basename: Optional[str] = None) -> List[str]:
        base = os.path.join(folder, basename or f"{self.name}_{stamp()}")
        out = [self.to_csv(base + ".csv")]
        xlsx = self.to_excel(base + ".xlsx")
        if xlsx:
            out.append(xlsx)
        return out


def verdict(passed: bool) -> str:
    return "PASS" if passed else "FAIL"
