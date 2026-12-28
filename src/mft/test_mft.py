#!/usr/bin/env python3
"""Tests for the FaislaDisk MFT parser reference implementation.

Run:  python3 -m unittest test_mft -v     (from this directory)
  or: python3 test_mft.py
"""

import random
import struct
import unittest

from make_fixtures import build_all, manifest, encode_runlist
from mft_parser import (
    SkipReason, decode_runlist, parse_mft_stream, parse_record,
    NS_DOS, NS_WIN32,
)

FIXTURES = build_all()
EXPECTED = manifest()


def parse(name):
    return parse_record(FIXTURES[name])


class TestFixtureOutcomes(unittest.TestCase):
    def test_every_fixture_matches_manifest(self):
        self.assertEqual(set(FIXTURES), set(EXPECTED))
        for name, exp in EXPECTED.items():
            with self.subTest(fixture=name):
                result = parse(name)
                self.assertEqual(result.ok, exp["ok"],
                                 f"{name}: {result.detail}")
                if not exp["ok"]:
                    self.assertEqual(result.skip_reason.value,
                                     exp["skip_reason"])
                    continue
                rec = result.record
                if "record" in exp:
                    self.assertEqual(rec.record_number, exp["record"])
                if "total_allocated" in exp:
                    self.assertEqual(rec.total_allocated,
                                     exp["total_allocated"])
                if "total_logical" in exp:
                    self.assertEqual(rec.total_logical, exp["total_logical"])
                if "canonical_names" in exp:
                    self.assertEqual(
                        [n.name for n in rec.canonical_names()],
                        exp["canonical_names"])


class TestNormalFile(unittest.TestCase):
    def test_fields(self):
        rec = parse("normal_file").record
        self.assertFalse(rec.is_directory)
        self.assertTrue(rec.in_use)
        self.assertEqual(rec.link_count, 1)
        self.assertEqual(len(rec.names), 2)
        win32 = [n for n in rec.names if n.namespace == NS_WIN32][0]
        dos = [n for n in rec.names if n.namespace == NS_DOS][0]
        self.assertEqual(win32.name, "report.pdf")
        self.assertEqual(win32.parent_record, 5)
        self.assertEqual(dos.name, "REPORT~1.PDF")
        # DOS alias dropped from canonical set (Win32 name, same parent).
        self.assertEqual([n.name for n in rec.canonical_names()],
                         ["report.pdf"])

    def test_allocated_sums_all_streams_including_ads(self):
        rec = parse("normal_file").record
        streams = {(s.name): s for s in rec.streams}
        self.assertEqual(streams[""].allocated, 8192)
        self.assertEqual(streams["thumb"].allocated, 4096)  # ADS counted
        self.assertEqual(rec.total_allocated, 8192 + 4096)
        self.assertEqual(rec.total_logical, 5000)
        self.assertEqual(streams[""].runs, [(1000, 2)])


class TestFolder(unittest.TestCase):
    def test_directory_and_index_allocation(self):
        rec = parse("folder").record
        self.assertTrue(rec.is_directory)
        self.assertEqual(rec.names[0].name, "Documents")
        # Directory space ($INDEX_ALLOCATION) counts as allocated.
        self.assertEqual(rec.total_allocated, 4096)
        self.assertEqual(rec.total_logical, 0)


class TestHardlinks(unittest.TestCase):
    def test_allocated_counted_once(self):
        rec = parse("hardlinked_file").record
        self.assertEqual(rec.link_count, 2)
        parents = {n.name: n.parent_record for n in rec.canonical_names()}
        self.assertEqual(parents, {"movie.mkv": 101, "movie-copy.mkv": 5})
        # The whole point: 16384 once, not per-link.
        self.assertEqual(rec.total_allocated, 16384)


class TestResident(unittest.TestCase):
    def test_resident_allocated_zero(self):
        rec = parse("resident_file").record
        self.assertEqual(rec.total_allocated, 0)
        self.assertEqual(rec.total_logical, len(b"hello faisla"))
        stream = rec.streams[0]
        self.assertTrue(stream.resident)
        self.assertEqual(stream.resident_value_len, 12)


class TestMultiRun(unittest.TestCase):
    def test_runs_decoded_with_sparse_hole_and_backwards_delta(self):
        rec = parse("multi_run_file").record
        self.assertEqual(rec.streams[0].runs,
                         [(5000, 4), (4500, 3), (None, 2), (9000, 1)])
        self.assertEqual(rec.total_allocated, 40960)
        self.assertTrue(rec.streams[0].flags & 0x8000)  # sparse flag


class TestReparse(unittest.TestCase):
    def test_symlink_is_flagged_leaf(self):
        rec = parse("reparse_symlink").record
        self.assertEqual(rec.reparse_tag, 0xA000000C)
        self.assertEqual(rec.total_allocated, 0)


class TestExtensionRecords(unittest.TestCase):
    def test_base_and_extension_flagged(self):
        base = parse("base_with_attr_list").record
        self.assertTrue(base.has_attribute_list)
        self.assertFalse(base.is_extension)
        ext = parse("extension_record").record
        self.assertTrue(ext.is_extension)
        self.assertEqual(ext.base_record, 108)
        self.assertEqual(ext.total_allocated, 8192)


class TestSkips(unittest.TestCase):
    def test_corrupt_fixup_skipped(self):
        r = parse("corrupt_fixup")
        self.assertFalse(r.ok)
        self.assertEqual(r.skip_reason, SkipReason.FIXUP_MISMATCH)

    def test_truncated_skipped(self):
        r = parse("truncated")
        self.assertFalse(r.ok)
        self.assertEqual(r.skip_reason, SkipReason.TRUNCATED)

    def test_deleted_skipped(self):
        r = parse("deleted")
        self.assertFalse(r.ok)
        self.assertEqual(r.skip_reason, SkipReason.NOT_IN_USE)

    def test_baad_and_empty_skipped(self):
        self.assertEqual(parse("baad_signature").skip_reason,
                         SkipReason.BAD_SIGNATURE)
        self.assertEqual(parse("empty_slot").skip_reason, SkipReason.EMPTY)

    def test_every_prefix_length_never_crashes(self):
        data = FIXTURES["normal_file"]
        for n in range(0, len(data) + 1):
            result = parse_record(data[:n])  # must not raise
            self.assertIsInstance(result.ok, bool)


class TestRunlistCodec(unittest.TestCase):
    def test_round_trip(self):
        cases = [
            [(0, 1)],
            [(1000, 2), (2000, 1)],
            [(5000, 4), (4500, 3), (None, 2), (9000, 1)],
            [(10**9, 123456)],
            [(None, 5)],
        ]
        for runs in cases:
            with self.subTest(runs=runs):
                self.assertEqual(decode_runlist(encode_runlist(runs)), runs)

    def test_malformed_runlists_raise_value_error(self):
        for bad in [b"", b"\x11\x01", b"\x10\x00\x00", b"\x99" + bytes(20)]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    decode_runlist(bad)


class TestStreamParsing(unittest.TestCase):
    def test_mixed_stream_counts(self):
        order = ["normal_file", "folder", "corrupt_fixup", "deleted",
                 "empty_slot", "hardlinked_file", "baad_signature"]
        blob = b"".join(FIXTURES[n] for n in order)
        records, stats = parse_mft_stream(blob)
        self.assertEqual(stats["ok"], 3)
        self.assertEqual(stats["fixup_mismatch"], 1)
        self.assertEqual(stats["not_in_use"], 1)
        self.assertEqual(stats["empty"], 1)
        self.assertEqual(stats["bad_signature"], 1)
        self.assertEqual([r.record_number for r in records], [100, 101, 102])
        # Allocated total across the stream: hardlink still counted once.
        self.assertEqual(sum(r.total_allocated for r in records),
                         12288 + 4096 + 16384)

    def test_trailing_partial_record_counted_not_crashed(self):
        blob = FIXTURES["folder"] + b"\xAB" * 100
        records, stats = parse_mft_stream(blob)
        self.assertEqual(len(records), 1)
        self.assertEqual(stats["trailing_bytes"], 100)


class TestRobustness(unittest.TestCase):
    def test_random_mutations_never_crash(self):
        rng = random.Random(20261228)
        base = bytearray(FIXTURES["multi_run_file"])
        for _ in range(1000):
            mutated = bytearray(base)
            for _ in range(rng.randint(1, 16)):
                mutated[rng.randrange(len(mutated))] = rng.randrange(256)
            result = parse_record(bytes(mutated))  # must not raise
            self.assertIsInstance(result.ok, bool)
            if result.ok:
                self.assertGreaterEqual(result.record.total_allocated, 0)

    def test_random_garbage_never_crashes(self):
        rng = random.Random(42)
        for size in (0, 1, 47, 48, 511, 512, 1024, 4096):
            for _ in range(50):
                blob = bytes(rng.randrange(256) for _ in range(size))
                parse_record(blob)  # must not raise


if __name__ == "__main__":
    unittest.main(verbosity=2)
