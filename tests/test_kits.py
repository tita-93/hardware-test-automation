import math

import pytest

from labtestkits import StabilityDetector, adaptive_interval, capability
from labtestkits.core.ntc import ntc_resistance_ohm, ntc_temperature_c
from labtestkits.demos import demo_accuracy, demo_capability, demo_ntc, demo_regulation


def test_stability_needs_full_window():
    d = StabilityDetector(25, tolerance=0.5, window_s=60)
    assert not d.add(0, 25.0)
    assert not d.add(30, 25.1)
    assert d.add(60, 24.9)
    assert not d.add(70, 26.0)  # outside tolerance resets stability


def test_adaptive_interval_bands():
    assert adaptive_interval(43, high=45) == 0.1
    assert adaptive_interval(37, high=45) == 0.2
    assert adaptive_interval(0, high=45) == 1.0


def test_ntc_roundtrip():
    r = ntc_resistance_ohm(37.0, 10_000, 3435)
    assert ntc_temperature_c(r, 10_000, 3435) == pytest.approx(37.0)
    assert ntc_resistance_ohm(25.0, 10_000, 3435) == pytest.approx(10_000)


def test_capability_known_values():
    vals = [9.0, 10.0, 11.0, 10.0] * 10
    res = capability(vals, lsl=7.0, usl=13.0)
    s = math.sqrt(sum((v - 10) ** 2 for v in vals) / (len(vals) - 1))
    assert res.pp == pytest.approx(6 / (6 * s))
    assert res.ppk == pytest.approx(3 / (3 * s))
    assert res.out_of_spec == 0
    one_sided = capability(vals, usl=13.0)
    assert one_sided.pp is None and one_sided.ppk == pytest.approx(res.ppk)


def test_demo_accuracy_finds_bad_sensor(tmp_path):
    res = demo_accuracy(out_dir=str(tmp_path), log=lambda m: None)
    assert res["per_sensor"]["sensor_A"]["result"] == "PASS"
    assert res["per_sensor"]["sensor_C"]["result"] == "FAIL"  # gain error by design
    assert res["soak"].all_stable
    assert any(f.endswith(".png") for f in res["files"])


def test_demo_regulation_passes(tmp_path):
    res = demo_regulation(out_dir=str(tmp_path), log=lambda m: None)
    assert res["passed"]


def test_demo_capability_passes(tmp_path):
    assert demo_capability(out_dir=str(tmp_path), log=lambda m: None)["passed"]


def test_demo_ntc_finds_thresholds(tmp_path):
    res = demo_ntc(out_dir=str(tmp_path), log=lambda m: None)
    rows = {r["limit"]: r for r in res["summary"].rows}
    assert rows["hot"]["cutoff_c"] == pytest.approx(45.0, abs=0.6)
    assert rows["hot"]["hysteresis_c"] == pytest.approx(3.0, abs=0.6)
    assert rows["cold"]["cutoff_c"] == pytest.approx(0.0, abs=0.6)
    assert res["passed"]


def test_results_block_formula_injection(tmp_path):
    from labtestkits import ResultTable
    t = ResultTable("x")
    t.add(name="=cmd|' /C calc'!A0", value=-1.5)
    t.to_csv(str(tmp_path / "x.csv"))
    text = (tmp_path / "x.csv").read_text()
    assert "'=cmd" in text and "-1.5" in text
