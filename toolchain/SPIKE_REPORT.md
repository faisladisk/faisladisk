# Sprint 0 Lane 1 — Blood Toolchain Spike Report

**Date:** 28 Dec 2026 · **Verdict: GO** (for Linux dev + CLI-first plan; Windows build
proof belongs to the CI lane and remains the Sprint 0 gate's other half)

## What was proven (evidence, this VM: Linux x86_64, Clang 23.1.8, RAM tight)

1. **Official release route exists and is pinnable.** Latest = Blood **0.0.25**
   (27 Dec 2026) on github.com/anomalyco/blood/releases, with per-archive SHA-256
   published in the release notes. Pin recorded in `PINNED.md`.
2. **Download + install works locally, checksum verified.**
   `blood-0.0.25-linux-x86_64.tar.gz`, 140,098,080 bytes,
   SHA-256 `0c5e9087…fd7e84` → `sha256sum -c` OK. Extracted 258 MB into
   `toolchain/blood-0.0.25/` (not system-wide). `blood --version` →
   `blood 0.0.25 (store vintage #e480e909)`.
3. **Hello world end-to-end.** `blood new hello` scaffold in `toolchain/hello/`;
   `blood check` ok (1.6 s cold), `blood test` 1/1 pass (3.9 s), `blood run` prints
   `hello from hello` (3.0 s). `blood build --release -o hello-bin` → **104 KB**
   stripped ELF, runs standalone; incremental rebuild 0.96 s.
4. **Filesystem probe works first-try.** Extended `hello/main.blood` with a `probe()`
   using `std.sys.Fs.list` + `Fs.stat` + `Stat.file_id()` (syntax from the bundled
   `share/skill/std.sig` signatures). `blood check` passed with no edits (2.4 s).
   Release binary **188 KB**; cold build with new code 9.5 s on a RAM-starved VM.
   Output on a temp dir with a hardlink + symlink (verified against GNU `stat`):

   ```
   entries=4
   a-hard.txt kind=file len=16 inode=72 nlink=2 file_id=[dev=90 low=72 high=0]
   a-sym.txt  kind=symlink len=5 inode=74 nlink=1 file_id=[dev=90 low=74 high=0]
   a.txt      kind=file len=16 inode=72 nlink=2 file_id=[dev=90 low=72 high=0]
   sub        kind=dir len=60 inode=71 nlink=2 file_id=[dev=90 low=71 high=0]
   ```

   Hardlink dedup data is present (same inode/file_id, nlink=2). Note: `Fs.stat`
   behaves lstat-like here — the symlink reports its own inode and `len` = target-path
   length, not the target's. Confirm semantics on Windows in Sprint 1 tests.

## std.sys.Fs surface audit (source: `blood-0.0.25/share/skill/std.sig`, v0.0.25)

Public service `std.sys.Fs` (shareable; `SystemFs` live layer, `SimFs` in-memory test
layer at std.sig:4272). Relevant signatures:

- `Fs.list(dir) -> Vec<DirEntry>`, `Fs.list_lossless(dir) -> DirListing` (keeps
  non-UTF8 names as bytes — important for real drives)
- `Fs.stat(path) -> Stat`, `Fs.lstat`, `Fs.stat_os/stat_follow_os` (OsPath variants),
  `Fs.read_link`, `Fs.resolve`, `Fs.open/read_at/size`, `Fs.mmap_ro_os`
- `struct Stat { kind, len, modified, inode, inode_hi, mode, dev, changed, nlink }`
  (std.sig:5295)
- `struct FileId { dev: u64, low: u64, high: u64 }` + `Stat.file_id() -> Option<FileId>`
  (std.sig:5294-5296) — 128-bit-capable identity, matches Windows file-ID shape
- `enum FileKind { File, Dir, Symlink, Other }`, `DirEntry { name, kind, hidden }`
- Bonus: `std.fs_ops.walk_dir(root) -> Vec<WalkEntry{path,is_dir,depth}>` exists
  (std.sig:1695-1698) — a ready recursive walk, though Sprint 1 needs a parallel,
  allocation-controlled walk of our own.

**Answers to the three audit questions:**

| Need | In public Fs API? | Evidence / consequence |
|---|---|---|
| Allocated-on-disk size | **No** — `Stat.len` is logical size only | Internal only: `std.sys.stat_blocks(CStat)` (std.sig:5527), Linux `std.os.StatxBuf.blocks` (std.sig:3520), Windows `WinFileStandardInfo.alloc_size` + `win_resolve_alloc_bytes` (std.sig:5782, 5793). FaislaDisk must get allocated size via Win32 FFI (`GetFileInformationByHandleEx`/`FILE_STANDARD_INFO`) or from the MFT itself — already the spec's plan. |
| File IDs (hardlink dedup) | **Yes** | `Stat.inode/inode_hi/dev/nlink` + `FileId{dev,low,high}`; proven live in the probe above. |
| Reparse-point info | **Partial** — kind only | `FileKind.Symlink` + `read_link` publicly; reparse *tag* is internal (`WinFileAttrTagInfo{attrs,reparse_tag}`, tag constants for mount-point/symlink/appexec, `win_is_symlink_or_junction`, std.sig:5776-5792). Junction vs symlink vs cloud-placeholder distinction needs FFI on Windows — again already spec'd; internals prove the platform layer can express it. |

Also absent publicly (expected, spec already routes around): raw volume/MFT access,
USN journal, volume free-space — all Win32 FFI in Phase 2/3.

## Exact repro commands

```sh
cd ~/workspace/faisladisk/toolchain
# install: see PINNED.md (download, sha256sum -c, extract)
./blood-0.0.25/blood --version
cd hello
../blood-0.0.25/blood check
../blood-0.0.25/blood test
../blood-0.0.25/blood build --release -o hello-bin
mkdir -p /tmp/faisla-probe/sub && printf 'hello faisladisk' > /tmp/faisla-probe/a.txt
ln /tmp/faisla-probe/a.txt /tmp/faisla-probe/a-hard.txt
ln -s a.txt /tmp/faisla-probe/a-sym.txt
cd /tmp/faisla-probe && ~/workspace/faisladisk/toolchain/hello/hello-bin
```

## Risks / open items

1. **Windows is still unproven by this lane** — target is experimental in 0.x;
   CI lane must produce a `BLOOD_CPU=x86-64` exe and Zefi must run it on the N4200.
   That, not Linux, is the Sprint 0 gate.
2. **Pre-alpha churn:** 7 releases in ~5 days, breaking changes each time, no compat
   before 1.0. Mitigation: hard pin (done), upgrade only between sprints.
3. **Allocated size + reparse tags need FFI** on Windows (audit above). FFI spike
   (kernel32 `CreateFileW`/`DeviceIoControl`) is the next risk to burn down, Sprint 0/1.
4. **Toolchain footprint:** 258 MB extracted + build cache under `~/.cache`;
   fine for CI/VM, never install on Zefi's PC for releases.
5. **Compile times** are acceptable (check ~2 s, small release build ~1-10 s even
   RAM-starved); incremental check was near-instant on re-run.
6. Ownership-checker gaps + unaudited crypto/TLS (upstream): FaislaDisk touches
   neither crypto nor TLS; parser stays bounds-checked + fuzz/property-tested per SDLC.

**Bottom line:** Blood 0.0.25 installs cleanly, builds tiny native binaries fast,
and its Fs API covers list/stat/file-id/hardlink needs for the Phase 1 walk scanner.
Allocated-size/reparse/MFT work is FFI territory exactly as Spec v1 assumed.
**GO** — proceed to Sprint 1 planning contingent on the Windows CI lane.
