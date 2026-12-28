# spikes/search — search glob filter (Sprint 6, Lane 7)

Pure-logic spike for the `search` command. Design: `docs/SEARCH.md`.

- `search.blood` — glob matcher (`*`/`?`, ASCII case-insensitive,
  basename vs full-path by separator presence), bare-word substring
  normalization, min-size/older-than filter, bounded top-N retention,
  parallel merge. No Fs/FFI.
- `main.blood` — demo entry (`search spike: 1 matched`).

Evidence (Blood 0.0.25, Linux): `blood check` ok, `blood test` 5/5
(glob basics, basename/full-path, normalize, filter+bounded-top,
merge), release build runs.

Blood lessons: `str.bytes()` does not exist — `std.bytes.of_str(s)`;
`Vec.insert`/`pop` raise `std.NotFound` (use push+bubble / `pop() ?? x`);
read params cannot be `move`d into a Vec (`.clone()`).

Limits: `?` is byte-wise (multi-byte UTF-8 names), no char classes or
escaping, files-only matching. Integration checklist in docs/SEARCH.md §6.
