# Pinned Blood toolchain — FaislaDisk

**Pin date:** 28 Dec 2026 (Sprint 0, Lane 1 spike). Upgrade only between sprints,
with full test pass (see `docs/SDLC.md`).

| Item | Value |
|---|---|
| Blood version | **0.0.25** (latest release at pin time; released 27 Dec 2026) |
| Release page | https://github.com/anomalyco/blood/releases (Blood 0.0.25) |
| Built from commit | `427981f4d5a53da52eaa1f70b75170bd23c2de46` (per release notes) |
| Linux x86_64 archive | `blood-0.0.25-linux-x86_64.tar.gz` (140,098,080 bytes) |
| Archive URL | https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz |
| **SHA-256 (published + verified locally)** | `0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84` |
| Windows x86_64 archive (experimental; CI lane) | `blood-0.0.25-windows-x86_64.zip`, SHA-256 `5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914` |
| linux-arm64 SHA-256 | `68a0dd09f4386ee8a39c4120857e015fc94afa1830ca98341bb7a0fb294b2249` |
| macos-arm64 SHA-256 | `d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566` |
| `blood --version` output | `blood 0.0.25 (store vintage #e480e909)` |
| Host requirements (Linux x86_64) | glibc 2.27+, Clang 16+, Haswell/Zen or newer CPU |
| Windows target CPU rule | Always `BLOOD_CPU=x86-64` (no AVX2 — Pentium N4200) |

## Local install (this VM, not system-wide)

```sh
cd ~/workspace/faisladisk/toolchain
curl -fsSL -o blood-0.0.25-linux-x86_64.tar.gz \
  https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz
echo "0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84  blood-0.0.25-linux-x86_64.tar.gz" | sha256sum -c -
mkdir -p blood-0.0.25 && tar xzf blood-0.0.25-linux-x86_64.tar.gz -C blood-0.0.25
./blood-0.0.25/blood --version
```

Extracted size 258 MB (`blood` 52.6 MB, `blood-dev` 4.9 MB, `std-store/`,
`share/skill/` with `SKILL.md` + `std.sig`/`pkg.sig` signature files).
Archive + extracted tree are gitignored; re-download + verify SHA to reproduce.
Official alternative route: the repo installer script
(`tools/install/install.sh`, installs to `~/.blood`, verifies SHA-256) — we use the
direct archive so the pin + hash are explicit and nothing lands outside the repo.

## Pinning rules

1. Every CI job and dev machine uses exactly 0.0.25 until a deliberate upgrade PR
   updates this file (version + all archive hashes) and tests pass.
2. Blood is early pre-alpha: no backward compatibility before 1.0, ownership checker
   has known gaps, crypto/TLS unaudited (upstream warning). FaislaDisk uses none of
   the crypto/TLS surface.
3. Release cadence is days (0.0.19 → 0.0.25 in five days); do not chase latest.
