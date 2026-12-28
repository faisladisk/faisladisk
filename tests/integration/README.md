# Integration QA (Sprint 1, Lane 6)

End-to-end checks that a scanner reproduces the synthetic-fixture manifest
**exactly** (TEST_PLAN.md principle 5: exact on synthetic, tolerant on real),
plus the first benchmark baseline.

## Run

```bash
python3 tests/integration/run_integration.py --seed 42
python3 tests/integration/run_integration.py --json-out /tmp/results.json
python3 tests/integration/run_integration.py --keep   # keep /tmp trees to inspect
```

Exit code 0 iff no FAIL (a missing Blood walker is SKIP, not FAIL).
Trees are generated under `/tmp/fd_integration_<pid>/` and deleted after.

## What it does

1. Generates `small` + `default` seeded trees via `tests/gen_test_tree.py`.
2. Walks each with the in-script **Python oracle** (iterative `os.scandir`,
   symlinks never followed, hardlinks deduped by `(dev, inode)`,
   apparent = per-name, unique = per-inode, allocated via `st_blocks`).
3. Compares file/unique/dir/symlink/item counts, apparent/unique logical
   bytes, and zero-byte count against the manifest — exact, no tolerance.
4. Builds a **10× hardlink-replicated** copy of the default tree
   (9,790 file entries; unique bytes must stay at the 1× value) and checks
   the same invariants at that scale.
5. Benchmarks oracle + Blood walker (if present) through
   `bench/bench_harness.py`: warm, 1 warmup discarded, median/min/range
   of 5. Process startup is included (click-to-results definition).
6. Polls `spikes/walk/` for a Blood walker executable (bounded wait,
   `--blood-wait` seconds), runs it on the default tree, parses its
   `key=value` output, and compares every reported field to the manifest.

## Honesty rules

- Numbers here are a **Linux VM baseline, not the Pentium N4200** reference
  hardware, and support **no speed claim** (BENCHMARK.md claim rules).
- The Python oracle's time is dominated by interpreter startup at this
  scale; it is a correctness oracle, not a competitor.
- Real-drive parity vs WizTree/WinDirStat (0.1% counts) and N4200 timing
  remain Sprint 1/2 exit items on Zefi's PC.
