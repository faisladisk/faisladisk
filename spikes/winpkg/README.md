# winpkg spike — Windows-only package reusing app/ (Sprint 5 Lane 2)

## Question
Can `app-win/` reuse `app/` modules via a Blood path dependency, keeping
kernel32 FFI out of the Linux app build? (Sprint 4 blocker: `ffi:` block in
`app/package.blood` breaks the Linux native link; no target-conditional FFI.)

## Answer: YES — path deps work, workspace required
Blood 0.0.25 `blood guide packages`: `Dep { name, source: .Path { path } }`
names a workspace folder. Proven constraints:
- Path dep must resolve to a **workspace member**; both packages declared in
  `workspace.blood` at their common ancestor (repo root). Without it:
  `dependency 'faisladisk' at '../../../app' does not resolve to a workspace member`.
- Symlinked member refused: `is a symbolic link, and a package path is a real
  directory inside the checkout`. No symlink trick.
- No imports: dep symbols are `faisladisk.format_size(...)` (namespace path).

## Built (skeleton, no app/ edits)
- `workspace.blood` (root): `Workspace { members: ["app", "app-win"] }`
- `app-win/package.blood`: name `faisladisk-win`, entry `faisladiskwin.main`,
  path dep `../app`, `ffi:` kernel32 `GetTickCount64` only (audit surface).
- `app-win/main.blood`: `shareable extern service Kernel32`, main prints
  `tick=<n> winpkg proof: 1.0 MiB` reusing `faisladisk.format_size`.
- `spikes/winpkg/app-win/` = the failed no-workspace attempt, kept as evidence.

## Evidence (Linux, Blood 0.0.25)
- `cd app-win && blood check` ok; `blood test` 49/49 (app 48 via dep + 1 new).
- `cd app && blood check` still ok with workspace present.
- Linux `blood build` of app-win expected to fail link (undefined
  GetTickCount64) — that is the point: FFI never enters the Linux app binary.
  Windows link/runtime UNPROVEN until windows-2022 CI builds app-win.

## Integration path
1. CI Windows job: `cd app-win && blood build --release -o ..\dist\faisladisk.exe`
   (BLOOD_CPU=x86-64); Linux job keeps building `app/`.
2. Move ffi-enum parser + enum_dir into app-win (symbols list grows there,
   never in app/package.blood); walker injection seam per ALLOCATED_WIRING.
3. Watch: workspace commands cover every member unless named — CI scripts
   must `cd` into the member (they already do for app/).
4. app/main.blood `pub fn main` provide PoolTasks inside a dep package:
   check/test passed; whether Windows build of app-win entry is affected is
   a CI proof item (guide warns fetched-library mains providing PoolTasks
   are refused; path/workspace dep may differ).
