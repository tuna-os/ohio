"""Unit tests for initramfs-list.py: newc cpio parsing and segment handling."""
import importlib.machinery
import importlib.util
import io
import shutil
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "initramfs-list.py"
loader = importlib.machinery.SourceFileLoader("ohio_initramfs_list", str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
initramfs_list = importlib.util.module_from_spec(spec)
loader.exec_module(initramfs_list)


def newc(name, body=b"", magic=b"070701"):
    """One newc entry: 110-byte header, NUL-terminated name, 4-byte padding."""
    raw = (name if isinstance(name, bytes) else name.encode()) + b"\0"
    fields = [0] * 13
    fields[6] = len(body)   # c_filesize
    fields[11] = len(raw)   # c_namesize
    header = magic + b"".join(b"%08X" % value for value in fields)
    assert len(header) == 110
    out = header + raw
    out += b"\0" * (-len(out) % 4)
    out += body
    out += b"\0" * (-len(body) % 4)
    return out


def archive(*names):
    return b"".join(newc(name, b"x" * i) for i, name in enumerate(names)) + newc("TRAILER!!!")


def drain(gen):
    """Collect a generator's yielded names and its return value."""
    names = []
    while True:
        try:
            names.append(next(gen))
        except StopIteration as stop:
            return names, stop.value


class EntriesTests(unittest.TestCase):
    def test_lists_names_in_order_and_returns_end_offset(self):
        data = archive("kernel", "kernel/x86", "init")
        names, end = drain(initramfs_list.entries(data))
        self.assertEqual(names, ["kernel", "kernel/x86", "init"])
        self.assertEqual(end, len(data))

    def test_skips_file_bodies_that_need_padding(self):
        # Bodies of 1, 2 and 3 bytes all pad to the next 4-byte boundary.
        data = b"".join(newc(f"f{n}", b"y" * n) for n in (1, 2, 3)) + newc("TRAILER!!!")
        names, _ = drain(initramfs_list.entries(data))
        self.assertEqual(names, ["f1", "f2", "f3"])

    def test_crc_magic_is_accepted(self):
        data = newc("a", magic=b"070702") + newc("TRAILER!!!")
        names, _ = drain(initramfs_list.entries(data))
        self.assertEqual(names, ["a"])

    def test_end_offset_excludes_data_after_the_trailer(self):
        first = archive("a")
        _, end = drain(initramfs_list.entries(first + archive("b")))
        self.assertEqual(end, len(first))

    def test_bad_magic_raises(self):
        data = b"X" * 6 + archive("a")[6:]
        with self.assertRaisesRegex(ValueError, "no cpio header at 0"):
            drain(initramfs_list.entries(data))

    def test_bad_magic_after_valid_entry_reports_its_offset(self):
        first = newc("a")
        data = first + b"junk" * 40
        with self.assertRaisesRegex(ValueError, f"no cpio header at {len(first)}"):
            drain(initramfs_list.entries(data))

    def test_archive_without_trailer_ends_with_none(self):
        names, end = drain(initramfs_list.entries(newc("a") + newc("b")))
        self.assertEqual(names, ["a", "b"])
        self.assertIsNone(end)

    def test_data_shorter_than_a_header_yields_nothing(self):
        self.assertEqual(drain(initramfs_list.entries(b"0707")), ([], None))

    def test_non_utf8_name_is_replaced_not_fatal(self):
        data = newc(b"bad\xff") + newc("TRAILER!!!")
        names, _ = drain(initramfs_list.entries(data))
        self.assertEqual(names, ["bad\ufffd"])


class SegmentsTests(unittest.TestCase):
    def test_concatenated_uncompressed_archives_are_separate_segments(self):
        data = archive("early/microcode") + archive("usr/bin/init")
        result = list(initramfs_list.segments(data))
        self.assertEqual(result, [(1, "uncompressed", ["early/microcode"]),
                                  (2, "uncompressed", ["usr/bin/init"])])

    def test_zero_padding_between_segments_is_skipped(self):
        data = archive("a") + b"\0" * 7 + archive("b") + b"\0" * 3
        self.assertEqual([s[2] for s in initramfs_list.segments(data)], [["a"], ["b"]])

    def test_empty_and_all_zero_input_yield_no_segments(self):
        self.assertEqual(list(initramfs_list.segments(b"")), [])
        self.assertEqual(list(initramfs_list.segments(b"\0" * 16)), [])

    def test_archive_without_trailer_is_the_last_segment(self):
        data = newc("a") + newc("b")
        self.assertEqual(list(initramfs_list.segments(data)), [(1, "uncompressed", ["a", "b"])])

    def test_zstd_segment_is_decompressed_and_ends_the_walk(self):
        plain = archive("usr/lib/modules")
        fake = subprocess.CompletedProcess(["zstd"], 0, stdout=plain)
        data = archive("early") + initramfs_list.ZSTD_MAGIC + b"frame"
        with mock.patch.object(initramfs_list.subprocess, "run", return_value=fake) as run:
            result = list(initramfs_list.segments(data))
        self.assertEqual(result, [(1, "uncompressed", ["early"]), (2, "zstd", plain)])
        run.assert_called_once_with(["zstd", "-dc"], input=initramfs_list.ZSTD_MAGIC + b"frame",
                                    stdout=subprocess.PIPE, check=True)

    def test_zstd_failure_propagates(self):
        error = subprocess.CalledProcessError(1, ["zstd", "-dc"])
        with mock.patch.object(initramfs_list.subprocess, "run", side_effect=error):
            with self.assertRaises(subprocess.CalledProcessError):
                list(initramfs_list.segments(initramfs_list.ZSTD_MAGIC + b"bad"))

    def test_garbage_raises_instead_of_looping(self):
        with self.assertRaises(ValueError):
            list(initramfs_list.segments(b"not a cpio archive" * 10))


class MainTests(unittest.TestCase):
    def run_main(self, tmp_data):
        path = Path(self.id() + ".img")
        with mock.patch("builtins.open", mock.mock_open(read_data=tmp_data)), \
                mock.patch.object(initramfs_list.sys, "argv", ["initramfs-list.py", str(path)]):
            out = io.StringIO()
            with redirect_stdout(out):
                initramfs_list.main()
        return out.getvalue()

    def test_prints_a_header_then_paths_for_each_segment(self):
        out = self.run_main(archive("a", "b") + archive("c"))
        self.assertEqual(out, "# segment 1 uncompressed\na\nb\n# segment 2 uncompressed\nc\n")

    def test_zstd_segment_prints_every_concatenated_archive(self):
        plain = archive("x") + b"\0\0" + archive("y", "z")
        fake = subprocess.CompletedProcess(["zstd"], 0, stdout=plain)
        with mock.patch.object(initramfs_list.subprocess, "run", return_value=fake):
            out = self.run_main(initramfs_list.ZSTD_MAGIC + b"frame")
        self.assertEqual(out, "# segment 1 zstd\nx\ny\nz\n")

    @unittest.skipUnless(shutil.which("zstd"), "zstd not installed")
    def test_real_zstd_round_trip(self):
        compressed = subprocess.run(["zstd", "-c"], input=archive("lib/modules", "init"),
                                    stdout=subprocess.PIPE, check=True).stdout
        out = self.run_main(archive("early") + compressed)
        self.assertEqual(out, "# segment 1 uncompressed\nearly\n# segment 2 zstd\nlib/modules\ninit\n")


if __name__ == "__main__":
    unittest.main()
