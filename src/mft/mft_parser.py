#!/usr/bin/env python3
"""FaislaDisk NTFS $MFT record parser — Python reference implementation.

Executable specification for the Sprint 3 Blood port. Parses one FILE record
(or a stream of records) from raw bytes by offset — no packed structs, mirroring
the constraint Blood's FFI imposes (spec section 5.2 / Blood feasibility lane).

Design rules (from DiskBlood_Spec_v1.md section 5.2):
  * Fixup (USA) validation is mandatory; failure => skip record + count.
  * Every offset/length bounds-checked; attribute walk monotonic, 8-aligned.
  * Allocated size = sum over non-resident streams, only from the
    lowest-VCN=0 extent of each stream, counted once per record regardless
    of hardlink count. Resident streams contribute allocated 0.
  * $FILE_NAME embedded sizes are a cache — never trusted for totals.
  * Reparse points are leaves: flagged + tag extracted, never followed.
  * Corrupt / truncated / deleted / BAAD records are skipped and counted,
    never crash the scan. parse_record() never raises.

Layout references: linux-ntfs documentation / forensic literature (third-party;
Microsoft publishes no complete on-disk NTFS spec). Every offset here must be
verified against a real volume dump before shipping (see README.md).
"""

from __future__ import annotations

import struct
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

SIG_FILE = b"FILE"
SIG_BAAD = b"BAAD"  # chkdsk-marked corrupt record

# Record header flags (offset 22)
REC_IN_USE = 0x0001
REC_IS_DIRECTORY = 0x0002

# Attribute types
AT_STANDARD_INFORMATION = 0x10
AT_ATTRIBUTE_LIST = 0x20
AT_FILE_NAME = 0x30
AT_OBJECT_ID = 0x40
AT_SECURITY_DESCRIPTOR = 0x50
AT_VOLUME_NAME = 0x60
AT_VOLUME_INFORMATION = 0x70
AT_DATA = 0x80
AT_INDEX_ROOT = 0x90
AT_INDEX_ALLOCATION = 0xA0
AT_BITMAP = 0xB0
AT_REPARSE_POINT = 0xC0
AT_EA_INFORMATION = 0xD0
AT_EA = 0xE0
AT_LOGGED_UTILITY_STREAM = 0x100
AT_END = 0xFFFFFFFF

ATTR_TYPE_NAMES = {
    AT_STANDARD_INFORMATION: "$STANDARD_INFORMATION",
    AT_ATTRIBUTE_LIST: "$ATTRIBUTE_LIST",
    AT_FILE_NAME: "$FILE_NAME",
    AT_OBJECT_ID: "$OBJECT_ID",
    AT_SECURITY_DESCRIPTOR: "$SECURITY_DESCRIPTOR",
    AT_VOLUME_NAME: "$VOLUME_NAME",
    AT_VOLUME_INFORMATION: "$VOLUME_INFORMATION",
    AT_DATA: "$DATA",
    AT_INDEX_ROOT: "$INDEX_ROOT",
    AT_INDEX_ALLOCATION: "$INDEX_ALLOCATION",
    AT_BITMAP: "$BITMAP",
    AT_REPARSE_POINT: "$REPARSE_POINT",
    AT_EA_INFORMATION: "$EA_INFORMATION",
    AT_EA: "$EA",
    AT_LOGGED_UTILITY_STREAM: "$LOGGED_UTILITY_STREAM",
}

# Attribute header flags (offset 12 in attribute header)
ATTR_FLAG_COMPRESSED = 0x0001
ATTR_FLAG_ENCRYPTED = 0x4000
ATTR_FLAG_SPARSE = 0x8000

# $FILE_NAME namespaces
NS_POSIX = 0
NS_WIN32 = 1
NS_DOS = 2
NS_WIN32_AND_DOS = 3

# DOS / file attribute flags inside $FILE_NAME and $STANDARD_INFORMATION
FILE_ATTR_READONLY = 0x00000001
FILE_ATTR_HIDDEN = 0x00000002
FILE_ATTR_SYSTEM = 0x00000004
FILE_ATTR_DIRECTORY = 0x10000000
FILE_ATTR_ARCHIVE = 0x00000020
FILE_ATTR_REPARSE_POINT = 0x00000400
FILE_ATTR_COMPRESSED = 0x00000800
FILE_ATTR_SPARSE_FILE = 0x00000200
FILE_ATTR_ENCRYPTED = 0x00004000

# Common reparse tags
REPARSE_TAG_SYMLINK = 0xA000000C
REPARSE_TAG_MOUNT_POINT = 0xA0000003  # junction / volume mount
REPARSE_TAG_CLOUD = 0x9000001A       # OneDrive cloud file (base tag family)
REPARSE_TAG_WOF = 0x80000017         # Windows Overlay Filter (CompactOS)

HEADER_MIN = 48          # NTFS 3.1+ FILE record header
ATTR_HEADER_RESIDENT = 24
ATTR_HEADER_NONRESIDENT = 64


class SkipReason(Enum):
    EMPTY = "empty"                    # all-zero slot (never used)
    BAD_SIGNATURE = "bad_signature"    # not FILE (incl. BAAD)
    TRUNCATED = "truncated"            # buffer shorter than record/sector math
    FIXUP_MISMATCH = "fixup_mismatch"  # USA validation failed
    NOT_IN_USE = "not_in_use"          # deleted / free record
    CORRUPT = "corrupt"                # structural nonsense in header


@dataclass
class FileName:
    name: str
    parent_record: int
    parent_sequence: int
    namespace: int
    dos_flags: int = 0
    reparse_tag: int = 0
    # Embedded sizes are a cache only — kept for diagnostics, never totalled.
    cached_allocated: int = 0
    cached_real: int = 0


@dataclass
class DataStream:
    """One $DATA (or $INDEX_ALLOCATION) attribute extent."""
    attr_type: int
    name: str                    # "" = unnamed; otherwise ADS name
    resident: bool
    allocated: int = 0           # bytes on disk (0 for resident)
    real: int = 0                # logical size
    lowest_vcn: int = 0
    highest_vcn: int = 0
    flags: int = 0               # compressed / sparse / encrypted
    runs: list = field(default_factory=list)  # [(lcn|None, length_clusters)]
    resident_value_len: int = 0


@dataclass
class MftRecord:
    record_number: int = -1      # from header (NTFS 3.1+); -1 if absent
    sequence: int = 0
    link_count: int = 0
    flags: int = 0
    is_directory: bool = False
    in_use: bool = False
    base_record: int = 0         # 0 = this is a base record
    base_sequence: int = 0
    is_extension: bool = False
    has_attribute_list: bool = False
    names: list = field(default_factory=list)        # list[FileName]
    streams: list = field(default_factory=list)      # list[DataStream]
    reparse_tag: int | None = None
    dos_permissions: int = 0     # from $STANDARD_INFORMATION
    created_filetime: int = 0
    modified_filetime: int = 0
    total_allocated: int = 0     # counted once per record (hardlink-safe)
    total_logical: int = 0       # unnamed $DATA real size (or resident len)
    diagnostics: list = field(default_factory=list)  # non-fatal problems

    def canonical_names(self) -> list:
        """Drop DOS 8.3 aliases when a Win32 name exists for the same parent."""
        win32_parents = {
            n.parent_record for n in self.names
            if n.namespace in (NS_WIN32, NS_WIN32_AND_DOS, NS_POSIX)
        }
        return [
            n for n in self.names
            if not (n.namespace == NS_DOS and n.parent_record in win32_parents)
        ]


@dataclass
class ParseResult:
    record: MftRecord | None = None
    skip_reason: SkipReason | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.record is not None


# --------------------------------------------------------------------------
# Bounds-checked primitive readers
# --------------------------------------------------------------------------

class _Corrupt(Exception):
    pass


def _need(buf: bytes, off: int, size: int, what: str) -> None:
    if off < 0 or size < 0 or off + size > len(buf):
        raise _Corrupt(f"{what} out of bounds (off={off} size={size} len={len(buf)})")


def _u8(buf, off):
    _need(buf, off, 1, "u8")
    return buf[off]


def _u16(buf, off):
    _need(buf, off, 2, "u16")
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf, off):
    _need(buf, off, 4, "u32")
    return struct.unpack_from("<I", buf, off)[0]


def _u64(buf, off):
    _need(buf, off, 8, "u64")
    return struct.unpack_from("<Q", buf, off)[0]


def _ref48(value: int) -> tuple[int, int]:
    """Split a 64-bit MFT reference into (record number, sequence)."""
    return value & 0x0000_FFFF_FFFF_FFFF, (value >> 48) & 0xFFFF


# --------------------------------------------------------------------------
# Runlist decoding
# --------------------------------------------------------------------------

def decode_runlist(data: bytes) -> list:
    """Decode an NTFS runlist into [(lcn|None, length_clusters), ...].

    lcn is None for sparse holes (offset-field size 0). Raises ValueError on
    malformed input; callers in the record parser convert that to a
    diagnostic, never a crash.
    """
    runs = []
    pos = 0
    current_lcn = 0
    while True:
        if pos >= len(data):
            raise ValueError("runlist missing terminator")
        header = data[pos]
        pos += 1
        if header == 0:
            break
        len_size = header & 0x0F
        off_size = (header >> 4) & 0x0F
        if len_size == 0 or len_size > 8 or off_size > 8:
            raise ValueError(f"runlist bad field sizes len={len_size} off={off_size}")
        if pos + len_size + off_size > len(data):
            raise ValueError("runlist truncated")
        length = int.from_bytes(data[pos:pos + len_size], "little")
        pos += len_size
        if length == 0:
            raise ValueError("runlist zero-length run")
        if off_size == 0:
            runs.append((None, length))  # sparse hole
        else:
            delta = int.from_bytes(
                data[pos:pos + off_size], "little", signed=True)
            pos += off_size
            current_lcn += delta
            if current_lcn < 0:
                raise ValueError("runlist negative LCN")
            runs.append((current_lcn, length))
    return runs


# --------------------------------------------------------------------------
# Fixup (Update Sequence Array)
# --------------------------------------------------------------------------

def _apply_fixup(buf: bytearray, sector_size: int) -> None:
    """Validate USA and restore sector-tail words in place.

    Raises _Corrupt with a SkipReason-worthy message on any mismatch.
    """
    if sector_size <= 0 or sector_size & (sector_size - 1):
        raise _Corrupt(f"bad sector size {sector_size}")
    if len(buf) < sector_size or len(buf) % sector_size != 0:
        raise _Corrupt(
            f"record length {len(buf)} not a multiple of sector {sector_size}")
    usa_offset = _u16(buf, 4)
    usa_count = _u16(buf, 6)  # number of u16 in USA = sectors + 1
    expected = len(buf) // sector_size + 1
    if usa_count != expected:
        raise _Corrupt(f"USA count {usa_count} != expected {expected}")
    _need(buf, usa_offset, usa_count * 2, "USA")
    usn = _u16(buf, usa_offset)
    for i in range(usa_count - 1):
        tail_off = (i + 1) * sector_size - 2
        if _u16(buf, tail_off) != usn:
            raise _Corrupt(f"fixup mismatch at sector {i} (tail != USN)")
        original = _u16(buf, usa_offset + 2 + i * 2)
        struct.pack_into("<H", buf, tail_off, original)


# --------------------------------------------------------------------------
# Attribute value parsers (each bounds-checked, diagnostics not crashes)
# --------------------------------------------------------------------------

def _parse_standard_information(rec: MftRecord, value: bytes) -> None:
    if len(value) >= 40:
        rec.created_filetime = _u64(value, 0)
        rec.modified_filetime = _u64(value, 8)
        rec.dos_permissions = _u32(value, 32)
    else:
        rec.diagnostics.append("$STANDARD_INFORMATION too short")


def _parse_file_name(rec: MftRecord, value: bytes) -> None:
    if len(value) < 66:
        rec.diagnostics.append("$FILE_NAME too short")
        return
    parent_record, parent_seq = _ref48(_u64(value, 0))
    name_len = _u8(value, 64)
    namespace = _u8(value, 65)
    name_bytes_len = name_len * 2
    if 66 + name_bytes_len > len(value):
        rec.diagnostics.append("$FILE_NAME name overruns value")
        name_bytes_len = max(0, len(value) - 66)
        name_bytes_len -= name_bytes_len % 2
    name = value[66:66 + name_bytes_len].decode("utf-16-le", errors="replace")
    rec.names.append(FileName(
        name=name,
        parent_record=parent_record,
        parent_sequence=parent_seq,
        namespace=namespace,
        dos_flags=_u32(value, 56),
        reparse_tag=_u32(value, 60),
        cached_allocated=_u64(value, 40),
        cached_real=_u64(value, 48),
    ))


def _parse_reparse_point(rec: MftRecord, value: bytes) -> None:
    if len(value) >= 4:
        rec.reparse_tag = _u32(value, 0)
    else:
        rec.diagnostics.append("$REPARSE_POINT too short")


# --------------------------------------------------------------------------
# Main record parser
# --------------------------------------------------------------------------

def parse_record(buf: bytes, sector_size: int = 512) -> ParseResult:
    """Parse one MFT FILE record. Never raises.

    Returns ParseResult(record=...) on success, or
    ParseResult(skip_reason=..., detail=...) for empty / bad-signature /
    truncated / fixup-mismatch / deleted / corrupt records.
    """
    try:
        return _parse_record_inner(bytes(buf), sector_size)
    except _Corrupt as exc:
        return ParseResult(skip_reason=SkipReason.CORRUPT, detail=str(exc))
    except Exception as exc:  # belt and braces: a scanner must not die here
        return ParseResult(skip_reason=SkipReason.CORRUPT,
                           detail=f"unexpected {type(exc).__name__}: {exc}")


def _parse_record_inner(raw: bytes, sector_size: int) -> ParseResult:
    if len(raw) == 0 or raw.strip(b"\x00") == b"":
        return ParseResult(skip_reason=SkipReason.EMPTY, detail="zero slot")
    if len(raw) < HEADER_MIN:
        return ParseResult(skip_reason=SkipReason.TRUNCATED,
                           detail=f"only {len(raw)} bytes")
    sig = raw[0:4]
    if sig != SIG_FILE:
        return ParseResult(skip_reason=SkipReason.BAD_SIGNATURE,
                           detail=f"signature {sig!r}")
    if len(raw) % sector_size != 0 or len(raw) < sector_size:
        return ParseResult(
            skip_reason=SkipReason.TRUNCATED,
            detail=f"length {len(raw)} not multiple of sector {sector_size}")

    buf = bytearray(raw)
    try:
        _apply_fixup(buf, sector_size)
    except _Corrupt as exc:
        msg = str(exc)
        reason = (SkipReason.FIXUP_MISMATCH if "fixup" in msg or "USA" in msg
                  else SkipReason.CORRUPT)
        return ParseResult(skip_reason=reason, detail=msg)

    rec = MftRecord()
    rec.sequence = _u16(buf, 16)
    rec.link_count = _u16(buf, 18)
    attrs_offset = _u16(buf, 20)
    rec.flags = _u16(buf, 22)
    rec.in_use = bool(rec.flags & REC_IN_USE)
    rec.is_directory = bool(rec.flags & REC_IS_DIRECTORY)
    bytes_used = _u32(buf, 24)
    base_ref = _u64(buf, 32)
    rec.base_record, rec.base_sequence = _ref48(base_ref)
    rec.is_extension = base_ref != 0
    if len(buf) >= 48:
        rec.record_number = _u32(buf, 44)

    if not rec.in_use:
        return ParseResult(skip_reason=SkipReason.NOT_IN_USE,
                           detail=f"record {rec.record_number} deleted/free")

    # Attribute walk: monotonic, bounds-checked, 8-byte aligned lengths.
    limit = min(len(buf), bytes_used) if 0 < bytes_used <= len(buf) else len(buf)
    pos = attrs_offset
    if pos < HEADER_MIN - 8 or pos >= limit:
        return ParseResult(skip_reason=SkipReason.CORRUPT,
                           detail=f"attrs_offset {pos} outside record")
    seen_stream_extents = set()  # (type, name) already counted for allocated

    while pos + 8 <= limit:
        attr_type = _u32(buf, pos)
        if attr_type == AT_END:
            break
        attr_len = _u32(buf, pos + 4)
        if attr_len < 16 or attr_len % 8 != 0 or pos + attr_len > limit:
            rec.diagnostics.append(
                f"attribute at {pos} bad length {attr_len}; walk stopped")
            break
        try:
            _parse_attribute(rec, buf, pos, attr_type, attr_len,
                             seen_stream_extents)
        except _Corrupt as exc:
            rec.diagnostics.append(f"attribute 0x{attr_type:02x}: {exc}")
        pos += attr_len  # monotonic: attr_len >= 16 guaranteed above
    else:
        rec.diagnostics.append("attribute walk hit record end without 0xFFFFFFFF")

    # Totals: allocated counted once per record (hardlinks share the record).
    rec.total_allocated = sum(
        s.allocated for s in rec.streams
        if not s.resident and s.lowest_vcn == 0
        and s.attr_type in (AT_DATA, AT_INDEX_ALLOCATION)
        and (s.attr_type, s.name) in seen_stream_extents
    )
    for s in rec.streams:
        if s.attr_type == AT_DATA and s.name == "" and s.lowest_vcn == 0:
            rec.total_logical = s.resident_value_len if s.resident else s.real
            break
    if rec.reparse_tag is None:
        for n in rec.names:
            if n.dos_flags & FILE_ATTR_REPARSE_POINT and n.reparse_tag:
                rec.reparse_tag = n.reparse_tag
                break
    return ParseResult(record=rec)


def _parse_attribute(rec, buf, pos, attr_type, attr_len, seen_extents):
    non_resident = _u8(buf, pos + 8)
    name_len = _u8(buf, pos + 9)
    name_offset = _u16(buf, pos + 10)
    attr_flags = _u16(buf, pos + 12)

    name = ""
    if name_len:
        _need(buf, pos + name_offset, name_len * 2, "attribute name")
        if name_offset + name_len * 2 > attr_len:
            raise _Corrupt("attribute name overruns attribute")
        name = bytes(buf[pos + name_offset:
                         pos + name_offset + name_len * 2]).decode(
                             "utf-16-le", errors="replace")

    if attr_type == AT_ATTRIBUTE_LIST:
        rec.has_attribute_list = True
        # Contents noted only in Sprint 0; extension merge is Sprint 3.
        return

    if not non_resident:
        if attr_len < ATTR_HEADER_RESIDENT:
            raise _Corrupt("resident attribute shorter than header")
        value_len = _u32(buf, pos + 16)
        value_offset = _u16(buf, pos + 20)
        if value_offset + value_len > attr_len:
            raise _Corrupt("resident value overruns attribute")
        value = bytes(buf[pos + value_offset: pos + value_offset + value_len])
        if attr_type == AT_STANDARD_INFORMATION:
            _parse_standard_information(rec, value)
        elif attr_type == AT_FILE_NAME:
            _parse_file_name(rec, value)
        elif attr_type == AT_REPARSE_POINT:
            _parse_reparse_point(rec, value)
        elif attr_type in (AT_DATA, AT_INDEX_ALLOCATION):
            rec.streams.append(DataStream(
                attr_type=attr_type, name=name, resident=True,
                allocated=0, real=value_len, flags=attr_flags,
                resident_value_len=value_len))
        # Other resident types ($INDEX_ROOT, $OBJECT_ID, ...) noted, ignored.
        return

    # Non-resident
    if attr_len < ATTR_HEADER_NONRESIDENT:
        raise _Corrupt("non-resident attribute shorter than header")
    lowest_vcn = _u64(buf, pos + 16)
    highest_vcn = _u64(buf, pos + 24)
    runlist_offset = _u16(buf, pos + 32)
    allocated = _u64(buf, pos + 40)
    real = _u64(buf, pos + 48)
    if runlist_offset >= attr_len:
        raise _Corrupt("runlist offset outside attribute")
    runs = []
    try:
        runs = decode_runlist(bytes(buf[pos + runlist_offset: pos + attr_len]))
    except ValueError as exc:
        rec.diagnostics.append(f"runlist decode failed: {exc}")
    if attr_type in (AT_DATA, AT_INDEX_ALLOCATION):
        key = (attr_type, name)
        if lowest_vcn == 0:
            if key in seen_extents:
                rec.diagnostics.append(
                    f"duplicate lowest-VCN=0 extent for {name!r}; counted once")
            seen_extents.add(key)
        rec.streams.append(DataStream(
            attr_type=attr_type, name=name, resident=False,
            allocated=allocated, real=real,
            lowest_vcn=lowest_vcn, highest_vcn=highest_vcn,
            flags=attr_flags, runs=runs))
    elif attr_type == AT_REPARSE_POINT:
        rec.diagnostics.append("non-resident $REPARSE_POINT (rare); tag not read")


# --------------------------------------------------------------------------
# Stream parsing (whole $MFT image or chunk)
# --------------------------------------------------------------------------

def parse_mft_stream(data: bytes, record_size: int = 1024,
                     sector_size: int = 512):
    """Parse consecutive records. Returns (records, stats Counter).

    stats keys: 'ok' plus each SkipReason value; 'trailing_bytes' for a
    final partial record. Records keep header record_number when present;
    callers streaming chunks should also track the stream index.
    """
    if record_size <= 0:
        raise ValueError("record_size must be positive")
    records = []
    stats: Counter = Counter()
    full = len(data) // record_size
    for i in range(full):
        chunk = data[i * record_size:(i + 1) * record_size]
        result = parse_record(chunk, sector_size=sector_size)
        if result.ok:
            records.append(result.record)
            stats["ok"] += 1
        else:
            stats[result.skip_reason.value] += 1
    trailing = len(data) - full * record_size
    if trailing:
        stats["trailing_bytes"] += trailing
    return records, stats
