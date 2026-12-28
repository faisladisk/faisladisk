"""FaislaDisk aggregation — executable specification (Sprint 0, Lane 4).

Semantics the Blood port must reproduce (spec §5–§6):
  * Allocated size is the primary metric; logical (apparent) is kept separate
    and the two are never conflated. Reclaimable is a Phase-5 concept and is
    deliberately NOT computed here.
  * Hardlinks: allocated/logical counted ONCE per file identity in the
    "unique" totals; "apparent" totals count every link (what Explorer-like
    folder sums show). unique <= apparent always.
  * Resident files have allocated == 0 (inside $MFT) — that is real, not a bug.
  * Unknown/unaccounted space is surfaced by reconcile(), never hidden.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional


@dataclass(frozen=True)
class FileEntry:
    path: str                       # Windows path, backslash separated
    logical: int                    # apparent size in bytes (>= 0)
    allocated: int                  # clusters consumed in bytes (>= 0)
    file_id: Optional[str] = None   # volume-scoped identity; None = assume unique
    is_dir: bool = False

    def __post_init__(self) -> None:
        if self.logical < 0 or self.allocated < 0:
            raise ValueError(f"negative size for {self.path!r}")


@dataclass
class Node:
    name: str
    path: str
    is_dir: bool = True
    logical_unique: int = 0
    allocated_unique: int = 0
    logical_apparent: int = 0
    allocated_apparent: int = 0
    file_count: int = 0
    dir_count: int = 0
    hardlink_dupes: int = 0        # extra links seen under this node
    children: dict[str, "Node"] = field(default_factory=dict)

    def percent_of(self, whole_allocated: int) -> float:
        return percent(self.allocated_unique, whole_allocated)


def _parts(path: str) -> list[str]:
    p = path.replace("/", "\\")
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return [s for s in p.split("\\") if s not in ("", ".")]


def rollup(entries: Iterable[FileEntry], root_path: str = "") -> Node:
    """Build a folder tree with rolled-up unique/apparent totals.

    Intermediate folders are created implicitly. A file identity
    (``file_id``) contributes to unique totals only at its first occurrence;
    later links add to apparent totals and ``hardlink_dupes`` only.
    """
    root = Node(name=root_path or "\\", path=root_path or "\\")
    seen_ids: set[str] = set()

    for e in entries:
        parts = _parts(e.path)
        if root_path:
            rp = _parts(root_path)
            if [s.lower() for s in parts[:len(rp)]] == [s.lower() for s in rp]:
                parts = parts[len(rp):]
        if not parts:
            continue

        is_dupe = e.file_id is not None and e.file_id in seen_ids and not e.is_dir
        if e.file_id is not None and not e.is_dir:
            seen_ids.add(e.file_id)

        chain = [root]
        node = root
        for i, part in enumerate(parts):
            key = part.lower()
            child = node.children.get(key)
            if child is None:
                child_path = (node.path.rstrip("\\") + "\\" + part) if node.path != "\\" else "\\" + part
                child = Node(name=part, path=child_path,
                             is_dir=e.is_dir or i < len(parts) - 1)
                node.children[key] = child
            node = child
            chain.append(node)

        for n in chain:
            n.logical_apparent += e.logical
            n.allocated_apparent += e.allocated
            if not is_dupe:
                n.logical_unique += e.logical
                n.allocated_unique += e.allocated
            else:
                n.hardlink_dupes += 1
            if e.is_dir:
                n.dir_count += 1
            else:
                n.file_count += 1
    return root


def top_n(root: Node, n: int = 20, metric: str = "allocated_unique",
          dirs_only: bool = False, files_only: bool = False) -> list[Node]:
    """Largest nodes in the tree (excluding the root itself), descending."""
    if metric not in ("allocated_unique", "logical_unique",
                      "allocated_apparent", "logical_apparent"):
        raise ValueError(f"unknown metric {metric!r}")
    out: list[Node] = []
    stack = list(root.children.values())
    while stack:
        node = stack.pop()
        if (not dirs_only or node.is_dir) and (not files_only or not node.is_dir):
            out.append(node)
        stack.extend(node.children.values())
    out.sort(key=lambda x: (-getattr(x, metric), x.path.lower()))
    return out[:max(n, 0)]


def type_breakdown(entries: Iterable[FileEntry]) -> list[tuple[str, int, int, int]]:
    """(extension, file_count, logical_unique, allocated_unique), largest first.

    Extension is lower-case without dot; extensionless files group under "".
    Hardlink duplicates are counted once (by file_id).
    """
    seen: set[str] = set()
    agg: dict[str, list[int]] = {}
    for e in entries:
        if e.is_dir:
            continue
        if e.file_id is not None:
            if e.file_id in seen:
                continue
            seen.add(e.file_id)
        name = _parts(e.path)[-1] if _parts(e.path) else ""
        ext = name.rsplit(".", 1)[-1].lower() if "." in name[1:] else ""
        row = agg.setdefault(ext, [0, 0, 0])
        row[0] += 1
        row[1] += e.logical
        row[2] += e.allocated
    rows = [(ext, c, log, alloc) for ext, (c, log, alloc) in agg.items()]
    rows.sort(key=lambda r: (-r[3], r[0]))
    return rows


def percent(part: int, whole: int) -> float:
    """Percentage 0..100; 0.0 when whole is 0 (never divide-by-zero, never NaN)."""
    if whole <= 0:
        return 0.0
    return part * 100.0 / whole


@dataclass(frozen=True)
class Reconciliation:
    volume_used: int
    accounted: int          # unique allocated in the tree
    metadata: int           # NTFS metadata/system bucket
    inaccessible: int       # skipped (permissions/locked in walk mode)
    corrupt: int            # unparsed records' estimated space
    unaccounted: int        # volume_used - everything above (may be negative = churn)


def reconcile(volume_used: int, accounted: int, metadata: int = 0,
              inaccessible: int = 0, corrupt: int = 0) -> Reconciliation:
    """Spec §6.1.5: totals reconcile or say why not — unaccounted is explicit."""
    unaccounted = volume_used - accounted - metadata - inaccessible - corrupt
    return Reconciliation(volume_used, accounted, metadata, inaccessible,
                          corrupt, unaccounted)


# --------------------------------------------------------------------------
# Size formatting — binary vs decimal is EXPLICIT, never ambiguous.
# Default binary with IEC labels (KiB/MiB/GiB) so "GB" always means 10^9.
# --------------------------------------------------------------------------

_BINARY = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
_DECIMAL = ["B", "KB", "MB", "GB", "TB", "PB"]


def format_size(nbytes: int, binary: bool = True, decimals: int = 1) -> str:
    if nbytes < 0:
        raise ValueError("negative size")
    step = 1024 if binary else 1000
    units = _BINARY if binary else _DECIMAL
    value = float(nbytes)
    unit = 0
    while value >= step and unit < len(units) - 1:
        value /= step
        unit += 1
    if unit == 0:
        return f"{nbytes} B"
    return f"{value:.{decimals}f} {units[unit]}"
