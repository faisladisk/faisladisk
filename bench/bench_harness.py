#!/usr/bin/env python3
"""Benchmark harness for FaislaDisk (Python stdlib only).

Times one command over N runs and reports median / min / max / range / mean /
stdev as JSON, following the spec's claims discipline (section 7):

- Report **median + min + range**, never best-run alone.
- Cold vs warm are different measurements. This harness CANNOT create a cold
  cache: a cold run is the first run after a reboot, one tool per reboot,
  order rotated across 3 sessions. `--mode cold` only labels the result and
  prints that reminder; it does not drop OS caches.
- Warm comparisons must interleave tools ABBA (A B B A A B...) so thermal /
  background drift hits both tools equally. Run this harness once per tool in
  that order, or use --compare to interleave two commands in one session.

Usage:
    python bench_harness.py --runs 5 --label faisladisk-walk -- faisladisk scan C:\\ --json
    python bench_harness.py --runs 5 --label wiztree --compare-label faisladisk \
        --compare "faisladisk scan C:\\ --json" -- WizTree64.exe C:\\ /export=...
    python bench_harness.py --runs 3 --json-out result.json -- python -c "pass"

Exit codes: 0 = all runs exited 0; 1 = at least one run failed/timed out
(results are still reported); 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "faisladisk-bench/1"


def peak_child_rss_bytes() -> int | None:
    """Peak RSS of waited-for children (POSIX only; None on Windows).

    On Windows, peak private bytes must come from the tool's own --bench JSON
    or a sampler (spec section 7); this harness reports null rather than
    guessing.
    """
    try:
        import resource
    except ImportError:
        return None
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    # ru_maxrss is KiB on Linux, bytes on macOS.
    return usage.ru_maxrss * 1024 if platform.system() == "Linux" else usage.ru_maxrss


def run_once(cmd: list[str], timeout: float | None) -> dict:
    start = time.perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        elapsed = time.perf_counter() - start
        return {
            "seconds": round(elapsed, 6),
            "exit_code": proc.returncode,
            "stdout_bytes": len(proc.stdout),
            "stderr_bytes": len(proc.stderr),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired:
        return {
            "seconds": round(time.perf_counter() - start, 6),
            "exit_code": None,
            "stdout_bytes": 0,
            "stderr_bytes": 0,
            "timed_out": True,
        }
    except OSError as exc:  # command not found, permission, etc.
        return {
            "seconds": round(time.perf_counter() - start, 6),
            "exit_code": None,
            "stdout_bytes": 0,
            "stderr_bytes": 0,
            "timed_out": False,
            "spawn_error": str(exc),
        }


def summarise(runs: list[dict]) -> dict:
    times = [r["seconds"] for r in runs]
    ok = [r for r in runs if r["exit_code"] == 0]
    summary = {
        "runs": len(runs),
        "successful_runs": len(ok),
        "median_seconds": round(statistics.median(times), 6),
        "min_seconds": round(min(times), 6),
        "max_seconds": round(max(times), 6),
        "range_seconds": round(max(times) - min(times), 6),
        "mean_seconds": round(statistics.fmean(times), 6),
        "stdev_seconds": round(statistics.pstdev(times), 6) if len(times) > 1 else 0.0,
        "all_exit_zero": len(ok) == len(runs),
    }
    return summary


def bench(label: str, cmd: list[str], runs: int, warmup: int,
          timeout: float | None) -> dict:
    for _ in range(warmup):
        run_once(cmd, timeout)  # discarded; warms caches for warm-mode runs
    results = [run_once(cmd, timeout) for _ in range(runs)]
    return {
        "label": label,
        "command": cmd,
        "warmup_runs_discarded": warmup,
        "run_details": results,
        "summary": summarise(results),
        "peak_child_rss_bytes": peak_child_rss_bytes(),
    }


def bench_interleaved(a_label: str, a_cmd: list[str], b_label: str,
                      b_cmd: list[str], runs: int, warmup: int,
                      timeout: float | None) -> list[dict]:
    """ABBA interleaving: order flips every pair so drift is shared."""
    for _ in range(warmup):
        run_once(a_cmd, timeout)
        run_once(b_cmd, timeout)
    a_runs: list[dict] = []
    b_runs: list[dict] = []
    order: list[str] = []
    for i in range(runs):
        pair = [("A", a_cmd, a_runs), ("B", b_cmd, b_runs)]
        if i % 2 == 1:
            pair.reverse()
        for tag, cmd, sink in pair:
            order.append(tag)
            sink.append(run_once(cmd, timeout))
    out = []
    for label, cmd, results in ((a_label, a_cmd, a_runs), (b_label, b_cmd, b_runs)):
        out.append({
            "label": label,
            "command": cmd,
            "warmup_runs_discarded": warmup,
            "run_details": results,
            "summary": summarise(results),
            "peak_child_rss_bytes": peak_child_rss_bytes(),
        })
    out[0]["interleave_order"] = "".join(order)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Time a command N runs; report median/min/range as JSON.")
    parser.add_argument("--runs", type=int, default=5,
                        help="measured runs per tool (default 5, per spec)")
    parser.add_argument("--warmup", type=int, default=0,
                        help="discarded warmup runs per tool (warm mode only)")
    parser.add_argument("--label", default="tool-a")
    parser.add_argument("--compare", metavar="CMD",
                        help="second command (shell-quoted string) to interleave ABBA")
    parser.add_argument("--compare-label", default="tool-b")
    parser.add_argument("--mode", choices=["cold", "warm", "unknown"],
                        default="unknown",
                        help="cache-state label recorded in output (see BENCHMARK.md)")
    parser.add_argument("--timeout", type=float, default=None,
                        help="per-run timeout in seconds")
    parser.add_argument("--note", default="",
                        help="free-text conditions note (power plan, Defender, ...)")
    parser.add_argument("--json-out", type=Path, help="also write JSON to this file")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="command to time, after --")
    args = parser.parse_args(argv)

    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        parser.error("no command given (put it after --)")
    if args.runs < 1:
        parser.error("--runs must be >= 1")

    if args.mode == "cold":
        print("NOTE: cold = first run after reboot, one tool per reboot, "
              "rotate order across 3 sessions. This harness cannot drop OS "
              "caches; --mode cold only labels the result.", file=sys.stderr)
    if args.mode == "cold" and args.warmup:
        print("WARNING: warmup runs destroy cold state; ignoring --warmup "
              "for cold mode.", file=sys.stderr)
        args.warmup = 0

    if args.compare:
        compare_cmd = shlex.split(args.compare, posix=(os.name != "nt"))
        tools = bench_interleaved(args.label, cmd, args.compare_label,
                                  compare_cmd, args.runs, args.warmup,
                                  args.timeout)
    else:
        tools = [bench(args.label, cmd, args.runs, args.warmup, args.timeout)]

    report = {
        "schema": SCHEMA,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "note": args.note,
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
        },
        "tools": tools,
    }
    if len(tools) == 2:
        a = tools[0]["summary"]["median_seconds"]
        b = tools[1]["summary"]["median_seconds"]
        report["median_ratio_a_over_b"] = round(a / b, 4) if b else None

    text = json.dumps(report, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n", encoding="utf-8")

    for tool in tools:
        s = tool["summary"]
        print(f"{tool['label']}: median {s['median_seconds']}s "
              f"min {s['min_seconds']}s range {s['range_seconds']}s "
              f"({s['successful_runs']}/{s['runs']} ok)", file=sys.stderr)

    return 0 if all(t["summary"]["all_exit_zero"] for t in tools) else 1


if __name__ == "__main__":
    sys.exit(main())
