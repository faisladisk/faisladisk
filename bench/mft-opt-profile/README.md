# MFT optimisation bench (Lane A profiling)

Synthetic 740,864-record volume matching the live N4200 run
(Downloads subtree 33,236 items / ~7 GiB, skipped 9,181). See
`docs/MFT_OPT_PROFILE.md` for composition, results and caveats.

Run (does not modify `app/` — works on a scratch copy):

```sh
mkdir -p /tmp/mftbench
cp bench/mft-opt-profile/{package.blood,types.blood,main.blood} /tmp/mftbench/
cp app/mft.blood /tmp/mftbench/
cd /tmp/mftbench
../../toolchain/blood-0.0.25/blood build --release -o /tmp/mftbench-bin
/tmp/mftbench-bin   # phase timings on stderr, ms
```

`types.blood` is a field-identical stand-in for the `walk.blood`
types `mft.blood` references, so the bench needs only the current
`app/mft.blood` copied in — re-copy it after every optimisation
change and compare phase timings before/after on the same machine.
