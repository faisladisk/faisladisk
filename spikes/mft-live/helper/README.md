# MFT live helper read loop (Sprint 7 Lane 2)

Helper side of the elevated MFT scan (`docs/MFT_HELPER.md` §5 steps
2–7). Own package inside `spikes/mft-live/helper/` so it cannot collide
with Lane 1's parent-side package in `spikes/mft-live/`; integration
merges both into `app/` (one binary, ADR-005).

## What is here

- `main.blood` (namespace `mftlivehelper`) — assembled from the proven
  spikes (geometry validation from `spikes/volume-geometry`, frame
  codec + runlist/extents from `spikes/mft-helper`, fixup rules from
  `spikes/mft-blood`) plus the new Lane 2 pieces:
  - **Bootstrap record-0 parse** — `extract_mft_runlist`: apply USA
    fixup, monotonic bounds-checked attribute walk, extract the unnamed
    non-resident `$DATA` runlist; `$ATTRIBUTE_LIST` presence reported.
    Reject reasons `BOOT_*` (bad sig / fixup / resident / no-data /
    corrupt), never a guess with admin rights.
  - **Chunk-stream planner** — `stream_plan_new` / `stream_next` /
    `StreamCursor`: validated extents → record-aligned 4 MiB chunks of
    segments (a chunk may span extent boundaries; sparse segments
    zero-fill and are counted for `END`). Stream is capped at
    `total_records * record_size`; cluster rounding and torn tail
    records are never streamed.
  - **Read loop** — `helper_stream(pipe, volume_path)`: open
    `\\?\Volume{<guid>}` `GENERIC_READ` share R|W (never lock/dismount)
    → `FSCTL_GET_NTFS_VOLUME_DATA` geometry, validated before any
    derived offset is used → `VOLUME_INFO` → bootstrap read at
    `mft_byte_offset` → runlist/extents/plan (coverage failure = the
    `$ATTRIBUTE_LIST` gate, docs §6: walk fallback) → per-segment
    seek + `read_exact_at` into a zeroed chunk buffer → `MFT_CHUNK`
    frames (seq from 1) → `END(total_records, total_bytes,
    sparse_runs)`. Any failure sends `FRAME_ERROR(stage, win32_error)`
    and returns the stage. Partial reads/writes loop through a scratch
    copy (the `@ptr` base-pointer offset question from
    `spikes/mft-helper` is sidestepped, ≤1 MiB copies).
  - `stream_assemble` — the planner driven against an in-memory volume
    image; tests prove byte-exact assembly over fragmented + sparse
    extents, and rejection when a segment reads past the image.
- `package.blood` — 9 kernel32 symbols, the audit surface: read-only
  volume open, one query IOCTL, seek/read, pipe write. No
  write/delete/lock/dismount symbol. `WriteFile` is the pipe client
  only; the volume handle is `GENERIC_READ`.
- `ffi_stub.c` — Linux/macOS sentinel definitions (`app/ffi_stub.c`
  pattern) so dev/release builds link and run off-Windows; a guard bug
  would surface as a stage error, never fabricated disk bytes.

## Evidence (Linux, Blood 0.0.25)

- `blood check` ok
- `blood test` **11/11** — geometry parse + `VOLUME_INFO` packing,
  geometry rejects, bootstrap extract (+attr-list flag), bootstrap
  rejects (BAAD/fixup/resident/truncated), fixup tail restore, extent
  coverage gate (under-cover + past-volume), planner contiguity/exact
  tail/cap, planner spanning extents+sparse, synthetic-volume assembly
  byte-exact + past-image reject, frame/payload layout, plan rejects.
- `blood build --dev` and `--release` link and run via the stub
  (`tick=0 pid=0`, exit 0); `gcc -fsyntax-only -Wall -Wextra` clean on
  `ffi_stub.c`.

## Limits / integration flags

- **UNCOMPILED-ON-WINDOWS**: kernel32 link, `DeviceIoControl` byte
  buffer, seek/read runtime, pipe framing against Lane 1's parent —
  windows-2022 CI proof, then a real admin run on Zefi's N4200
  (geometry vs `fsutil fsinfo ntfsinfo`, totals vs the parity gate).
- Caller contract: pipe already connected + `HELLO` sent, argv already
  validated (`spikes/mft-helper` schema), `volume_path` built from the
  validated GUID with no trailing backslash. Wiring those is the
  integration lane's job; `helper_stream` returns 0 or the stage.
- Only the base record's runlist is read; extension-record stitching
  stays out (docs §6) — under-covering runlists reject to walk.
- Scratch-copy partial I/O is correctness-first; revisit only if
  profiling on the N4200 ever shows the copy.
