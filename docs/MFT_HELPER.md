# FaislaDisk — Elevated MFT Helper: Protocol & Read Sequence

**Status:** Sprint 3 Lane 5 groundwork, 29 Dec 2026 · **Implements:** ADR-005
(same-binary `--elevated-helper`), ARCHITECTURE §2/§7 · **Draft code:**
`spikes/mft-helper/` (`blood check` ok, `blood test` 6/6 on Linux;
UNCOMPILED-ON-WINDOWS — §8 lists what CI + a real admin dump must prove)

The helper exists for one reason: raw `$MFT` reads need admin rights, and
the parser that consumes those bytes must never hold them. This doc fixes
the channel, the wire format, and the exact read sequence so Sprint 3
integration is wiring, not design.

## 1. What the helper is and is not

- Same binary, re-invoked as `--elevated-helper` after the user picks
  "Fast MFT scan" and approves UAC (plain-language consent copy first,
  EN/Roman Urdu; declining falls back to walk, no nagging).
- It does exactly: connect to the parent's pipe → open one volume
  `GENERIC_READ` → `FSCTL_GET_NTFS_VOLUME_DATA` → bootstrap `$MFT`
  record 0 → decode that record's `$DATA` runlist itself → stream raw
  `$MFT` chunks → exit.
- It accepts **no commands** from the parent after connecting. This is the
  load-bearing security rule: an unelevated parent must never steer an
  elevated reader. That is why the helper decodes the runlist itself
  instead of the parent parsing record 0 and sending extents back — a
  request/response design would let any unelevated process that can reach
  the pipe ask the helper to read arbitrary volume offsets.
- No write/delete/lock/dismount symbol is declared in the helper package
  (`spikes/mft-helper/package.blood` symbol list is the audit surface:
  CreateFileW, CloseHandle, GetLastError, GetCurrentProcessId,
  DeviceIoControl, SetFilePointerEx, ReadFile, WriteFile — all kernel32).
- Fixed argv schema, nothing else is parsed:
  `--elevated-helper --pipe <name> --volume <guid> --nonce <hex32> --mode mft`
  Any deviation exits 2 before touching the disk. `--mode` is an enum
  (`mft` now; `usn` reserved for Phase 3 reuse of this channel), never a
  path or command.

## 2. Channel decision: named pipe, parent as server

**Stdout binary stream — rejected, in fact impossible.** Elevation goes
through `ShellExecuteEx` with the `runas` verb; there is no way to hand
the elevated process a redirected stdout handle (no `STARTUPINFO` std
handles across the elevation boundary, and `CreateProcess` cannot
elevate). A helper writing `$MFT` bytes to its own console would also
corrupt them (console codepage/translation) and give no framing, no
backpressure signal, and no cancellation channel.

**Named pipe — chosen, parent creates it before elevation:**

1. Parent (unelevated) creates `\\.\pipe\faisladisk-mft-<random128>` with
   `FILE_FLAG_FIRST_PIPE_INSTANCE` (squat-proof: creation fails if the
   name exists), message-or-byte mode = byte, inbound only
   (`PIPE_ACCESS_INBOUND`), and a security descriptor granting access to
   the current user only. The elevated helper runs as the same user with
   an admin token, so the per-user ACL admits it and nobody else.
2. Parent launches the helper via `ShellExecuteEx(runas)` with the argv
   schema above. UAC declined ⇒ `ERROR_CANCELLED` (1223) ⇒ walk fallback
   with a visible notice.
3. Helper connects as pipe **client** (`CreateFileW`, `GENERIC_WRITE`,
   `OPEN_EXISTING`). Parent accepts exactly one connection, then closes
   the listening instance — no second client can ever attach.
4. Parent validates the helper before trusting a byte: first frame must
   be `HELLO` echoing the 128-bit nonce from argv, protocol version must
   match, and `GetNamedPipeClientProcessId` must equal the PID
   `ShellExecuteEx` returned. Any mismatch ⇒ close pipe, walk fallback.
   (Nonce stops a same-user process that guessed the pipe name from
   impersonating the helper and feeding the parser crafted records;
   PID check stops it even if it read the nonce from the helper's
   command line — command lines are visible to same-user processes, so
   the nonce alone is not authentication, only anti-accident.)
5. Flow control is the pipe itself: helper writes synchronously in
   ≤1 MiB `WriteFile` calls; a full pipe blocks the helper, which is
   exactly the backpressure a 4-core N4200 wants. No credits/window
   protocol needed.
6. Cancellation: parent closes the pipe. The helper's next `WriteFile`
   fails `ERROR_BROKEN_PIPE` (109) and it exits. This is the *only* stop
   signal — the unelevated parent cannot terminate an elevated process,
   so the helper must never block anywhere except pipe write and volume
   read, and both are bounded by chunk size.

Helper-as-server was considered and rejected: an elevated process
creating a named object with a predictable name is a squat/impersonation
target, and the parent would have to poll for its existence.

## 3. Trust boundaries

| Direction | Trusted? | Rule |
|---|---|---|
| argv → helper | No | Strict schema, GUID/hex shape validated, mode enum; anything else exits 2 |
| parent → helper (pipe) | — | No data flows this way at all (`PIPE_ACCESS_INBOUND` on parent side) |
| helper → parent (pipe) | No | Frames length-capped, sequence-checked, payload treated as raw untrusted disk bytes by `src/mft` |
| disk → helper | No | Geometry sanity bounds, runlist/extent validation before any seek (§5) |
| disk → parser (parent) | No | Existing rule: bounds-checked, fixup-validated, fuzzed (ARCHITECTURE §7) |

The helper's own disk parsing is deliberately minimal — one record's
attribute walk to find the unnamed `$DATA` runlist — because every byte
it parses is parsed with admin rights. Everything else is streamed raw
to the unelevated parser.

## 4. Wire format (protocol v1)

Frame = 16-byte header + payload, all integers little-endian, explicit
byte packing (never struct memcpy — wire format must not depend on
`@repr(C)` padding):

```
u32 magic "FDM1" (0x46444D31) | u8 type | u8 flags=0 | u16 reserved=0
u32 seq | u32 payload_len
```

`payload_len` hard cap 16 MiB (`MAX_FRAME_PAYLOAD`); a larger value is a
protocol error ⇒ parent closes the pipe and falls back to walk. `seq`
starts at 1 for the first `MFT_CHUNK` and increments by 1; control frames
use seq 0. A gap or duplicate seq ⇒ abort to walk (never try to
resynchronise a metadata stream).

| Type | Name | Payload |
|---|---|---|
| 1 | `HELLO` | u32 proto_version, u32 helper_pid, 16-byte nonce echo |
| 2 | `VOLUME_INFO` | Serialized `NTFS_VOLUME_DATA_BUFFER` fields (volume_serial, total/free clusters, bytes_per_sector, bytes_per_cluster, bytes_per_file_record_segment, mft_valid_data_length, mft_start_lcn) — parent needs geometry before chunks arrive |
| 3 | `MFT_CHUNK` | u64 first_record, then raw records; length is a whole multiple of record size |
| 4 | `END` | u64 total_records, u64 total_bytes, u32 sparse_runs_zero_filled |
| 5 | `ERROR` | u32 stage, u32 win32_error (stages below) |

Chunk size 4 MiB of records (`CHUNK_BYTES`, record-aligned: 4096 records
@1024 B, 1024 @4096 B). Rationale: large enough that pipe/copy overhead
is negligible vs the ~400 MB/s SATA floor, small enough that the parent
holds ≤3 chunk buffers (reader + 2 in flight to parser workers) inside
the ARCHITECTURE §5 transient budget, and a chunk boundary is always a
record boundary so the 3 parser workers take disjoint record ranges with
no reassembly. `first_record` makes each chunk self-locating even though
seq already orders them — defence in depth for the SoA index, whose
index *is* the record number (ADR-003).

Error stages: 1 pipe-connect, 2 volume-open, 3 volume-data,
4 bootstrap-read, 5 runlist, 6 stream-read, 7 pipe-write. On any stage
failure after the pipe is up, the helper sends `ERROR(stage,
GetLastError())` and exits with code = stage; before the pipe is up it
just exits with the stage code. The parent maps stage+error to a
localised notice ("Fast scan unavailable: … — using standard scan") and
proceeds by walk. `ERROR_ACCESS_DENIED` (5) at stage 2 means elevation
did not actually grant volume access (e.g. policy) — same fallback, no
retry loop, no suggestion to disable anything.

## 5. Read sequence (helper side)

1. **Connect pipe** (§2 step 3), send `HELLO`.
2. **Open volume**: `CreateFileW("\\?\Volume{<guid>}", GENERIC_READ,
   FILE_SHARE_READ|FILE_SHARE_WRITE, OPEN_EXISTING,
   FILE_FLAG_SEQUENTIAL_SCAN)`. No trailing backslash — with one it opens
   the root directory, without it the volume itself. GUID form, not
   `\\.\C:`, so the target is unambiguous if drive letters move and the
   argv schema carries no path. Never lock, never dismount: the volume
   stays live and mounted; the scan is a snapshot of a moving target and
   is labelled as such (churn shows up as fixup/sequence mismatches the
   parser already counts).
3. **Volume data**: `DeviceIoControl(FSCTL_GET_NTFS_VOLUME_DATA
   = 0x00090064, no input, 96-byte output)`. Require
   `bytes_returned == 96`, then geometry sanity (`geometry_sane()` in
   the spike): sector ∈ {512, 4096}, cluster ∈ (0, 2 MiB], record size
   ∈ {1024, 4096}, `total_clusters > 0`, `mft_valid_data_length > 0`,
   `0 ≤ mft_start_lcn < total_clusters`. Outside ⇒ `ERROR` stage 3.
   Send `VOLUME_INFO`.
4. **Bootstrap record 0**: seek to `mft_start_lcn * bytes_per_cluster`
   (`SetFilePointerEx`, `FILE_BEGIN`), `ReadFile` one record. This is
   `$MFT`'s own FILE record. Minimal parse in the helper: verify `FILE`
   signature, walk attributes (bounds-checked, monotonic progress — same
   rules as `src/mft`), find the **unnamed, non-resident `$DATA`**
   attribute, extract its runlist bytes. If an `$ATTRIBUTE_LIST` (0x20)
   is present, the runlist may continue in extension records — see §6.
5. **Decode + validate runlist** (`decode_runlist` +
   `runs_to_extents`, ported from `src/mft/mft_parser.py`): signed LCN
   deltas, sparse holes flagged; every extent must lie inside
   `total_clusters`; total runlist bytes must cover
   `mft_valid_data_length` and not exceed it by more than 1024 clusters.
   Failure ⇒ `ERROR` stage 5. Record count =
   `mft_valid_data_length / record_size` (floor — a torn tail record is
   never streamed).
6. **Stream**: walk extents in order; for each, seek + read sequentially
   into a 4 MiB record-aligned buffer, emitting `MFT_CHUNK` frames with
   running `first_record`. Sparse runs (should not occur in `$MFT`
   `$DATA`) are zero-filled and counted for `END.sparse_runs` so the
   parent labels the snapshot. Short reads are looped; a read that
   returns 0 bytes mid-extent or an error ⇒ `ERROR` stage 6 (parent
   keeps already-parsed chunks as a labelled partial or falls back —
   parent-lane decision, default: fall back to walk for a clean result).
7. **Finish**: `END(total_records, total_bytes, sparse_runs)`, close
   volume and pipe, exit 0. Parent cross-checks totals against
   `VOLUME_INFO` geometry and chunk seq/first_record continuity before
   presenting the index as complete.

Parent side mirror: reader thread reassembles frames (header may split
across pipe reads — accumulate exactly 16 bytes, then exactly
`payload_len`), hands chunk payloads to the 3 parser workers, tracks
seq/first_record/total, and treats any protocol violation as
abort-to-walk. Progress = records received / total records from
`VOLUME_INFO` — real progress, no fake percentage (CLI spec rule).

## 6. Known hard cases (decided, not deferred silently)

- **`$MFT` with `$ATTRIBUTE_LIST` / extension records** (very fragmented
  `$MFT`): v1 helper reads only the base record's runlist. If an
  attribute list is present *and* the base runlist does not cover
  `mft_valid_data_length`, validation in step 5 fails ⇒ stage-5 error ⇒
  walk fallback, labelled. Targeted extension-record reads are a later
  sprint; they need record-number→offset mapping that only exists once
  enough of the runlist is known (chicken-and-egg), and guessing wrong
  with admin rights is worse than walking.
- **4096-byte records / 4Kn**: handled by geometry, not constants —
  record size comes from `VOLUME_INFO` everywhere (chunk planning,
  record count, parser stride).
- **Volume churn during scan**: expected; sequence numbers + fixup catch
  torn records, parser counts them, snapshot carries start/end times.
  No volume lock, ever.
- **Non-NTFS / ReFS / exFAT**: `FSCTL_GET_NTFS_VOLUME_DATA` fails or
  geometry sanity rejects ⇒ walk. Engine selection already routes these
  to walk (ARCHITECTURE §2); the helper is a backstop, not the decider.
- **Helper hangs**: parent-side watchdog — no frame for N seconds
  (default 30) ⇒ close pipe (helper dies on next write; if it is stuck
  in a volume read, it exits when the read returns and the write fails)
  and fall back to walk. The parent never waits unboundedly on an
  elevated process it cannot kill.

## 7. What this design deliberately does not do

- No USN Journal yet (Phase 3 reuses pipe + framing with `--mode usn`
  and new frame types; version bump if payloads change).
- No incremental/resume: a failed fast scan restarts as walk, not as a
  resumed stream. Simplicity beats saving one rescan.
- No compression of chunks: `$MFT` records compress well, but CPU is the
  scarce resource on the N4200 and the pipe is local memory-speed.
- No helper-side filtering: streaming everything keeps the elevated code
  tiny; the unelevated parser decides what matters.

## 8. Proof checklist (before Sprint 3 integration trusts this)

Linux, done in this lane: `blood check` ok; `blood test` 6/6 (frame
header layout, runlist single/sparse/backwards-delta, malformed-runlist
rejection, extent validation, chunk planning).

Windows CI (windows-2022, gated job): link the spike package with
`BLOOD_CPU=x86-64`; verify constants against SDK headers
(`FSCTL_GET_NTFS_VOLUME_DATA`, share flags, `ERROR_BROKEN_PIPE`);
resolve the `write_all` partial-write buffer-offset question flagged in
the spike (sub-slice semantics vs scratch copy — `@ptr` passes the base
pointer, so offsetting needs a verified idiom); confirm pipe client
connect + `WriteFile` framing against a parent-side test harness.

Real volume (Zefi's PC, admin, one-off dump): open `\\?\Volume{…}` for
C:, `bytes_returned == 96`, geometry values sane vs `fsutil fsinfo
ntfsinfo C:`, record 0 signature + runlist decode, first chunks parse
with the Python reference parser, totals vs WizTree/WinDirStat parity
gate (counts 0.1%, allocated 0.05% — spec §5). Until this dump exists,
every offset in §5 is "documented layout", not verified fact — same
caveat as `src/mft/README.md`.

## 9. Integration seams for other Sprint 3 lanes

- **Parent IPC client** belongs in `src/scan` (ARCHITECTURE §3: scan owns
  helper spawn/IPC client, never parses MFT bytes). Frame constants and
  pure helpers move from the spike into a shared module both sides
  import — one definition of the wire format, tested once.
- **Parser workers** consume `MFT_CHUNK` payloads keyed by
  `first_record`; chunk = disjoint record range, matching the SoA
  slice design.
- **Progress UI** reads records-received/total from the client; the
  walk path reports its own counters behind the same interface.
- **Consent + fallback copy** needs EN/Roman Urdu strings (ADR-006):
  why admin, read-only promise, decline = standard scan. Add to locale
  files with key parity when the lane lands.
