#!/usr/bin/env python3
"""Unit tests for bench/mft_bench.py pure logic (no Blood build needed).

Run: python3 -m pytest bench/test_mft_bench.py   (or plain python3)
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
import mft_bench as mb


def test_synced_text_is_verbatim_except_namespace():
    text, sha = mb.synced_text()
    app = mb.APP_MFT.read_text(encoding="utf-8")
    assert len(sha) == 64
    assert text.splitlines()[2] == "namespace mftbench"
    # Everything after the 2-line header + namespace equals the app file
    # after its namespace line, byte for byte.
    assert text.split("\n", 3)[3] == app.split("\n", 1)[1]
    assert sha in text.splitlines()[0]


def test_summarise_median_min_range():
    s = mb.summarise([3000, 1000, 2000, 9000])  # microseconds
    assert s["median_ms"] == 2.5
    assert s["min_ms"] == 1.0
    assert s["range_ms"] == 8.0
    assert s["runs"] == 4


def _fake_run(build_us, checksum=42):
    return {
        "wall_s": 1.0,
        "shape": {"records": 740000, "gen_us": 5000},
        "scenarios": {"volume": {
            "build_us": build_us, "clone_us": 100, "checksum": checksum,
            "files": 10, "dirs": 2, "skipped": 0}},
    }


def test_bench_binary_aggregates_and_checks_checksum():
    args = SimpleNamespace(total=740000)
    out = mb.bench_binary("current", Path("bin"), args,
                          [_fake_run(2000), _fake_run(1000), _fake_run(3000)])
    assert out["scenarios"]["volume"]["median_ms"] == 2.0
    assert out["scenarios"]["volume"]["records_per_sec"] == 370_000_000
    try:
        mb.bench_binary("current", Path("bin"), args,
                        [_fake_run(1000, checksum=1), _fake_run(1000, checksum=2)])
    except SystemExit:
        pass
    else:
        raise AssertionError("checksum drift across runs must abort")


def test_compare_block_ratio_and_parity():
    cur = {"scenarios": {"volume": {"median_ms": 50.0, "checksum": 7}}}
    ref = {"scenarios": {"volume": {"median_ms": 100.0, "checksum": 7}}}
    block = mb.compare_block(cur, ref, "before")
    c = block["scenarios"]["volume"]
    assert c["speedup_x"] == 2.0
    assert c["ratio_current_over_other"] == 0.5
    assert c["checksum_match"] is True
    ref["scenarios"]["volume"]["checksum"] = 8
    assert mb.compare_block(cur, ref, "before")["scenarios"]["volume"][
        "checksum_match"] is False


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
