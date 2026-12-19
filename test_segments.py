import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

from segments import merge, read_flags

HERE = Path(__file__).resolve().parent


class SegmentTests(unittest.TestCase):
    def test_short_gap_exact_boundary_and_eof(self):
        flags = list(read_flags((HERE / "frames.txt").read_text().splitlines()))
        self.assertEqual(len(list(merge(flags, 160, 1))), 3)
        self.assertEqual(list(merge(flags, 160, 30)), [
            dict(start_ms=0, end_ms=50, confirmed_ms=80, reason="silence"),
            dict(start_ms=80, end_ms=90, confirmed_ms=None, reason="eof")])

    def test_confirmation_rounds_up_to_whole_frames(self):
        span, = merge([0, 1] + [0] * 7, 256, 100)
        self.assertEqual((span["start_ms"], span["end_ms"], span["confirmed_ms"]), (16, 32, 144))

    def test_unknown_breaks_without_silence_confirmation(self):
        spans = list(merge([-1, 1, 0, -1, 1], 160, 30))
        self.assertEqual([s["reason"] for s in spans], ["unknown", "eof"])
        self.assertIsNone(spans[0]["confirmed_ms"])
        self.assertEqual(spans[0]["end_ms"], 20)

    def test_flags_take_precedence_over_rounded_probabilities(self):
        self.assertEqual(list(read_flags(["[0] -1, -1", "[1] 0.500000, 1", "[2] 0.500000, 0"])),
                         [-1, 1, 0])

    def test_invalid_input(self):
        for text in ("", "[1] 0, 0", "[0] 1, 1\n[2] 0, 0", "[0] 1, 1\n[0] 0, 0",
                     "[0] 0, -1", "[0] 1e999, 1", "[0] -1, 1", "[0] 0, 2"):
            with self.assertRaises(ValueError):
                list(read_flags(text.splitlines()))
        for args in (([2], 160, 1), ([], 80, 1), ([], 256, 0)):
            with self.assertRaises(ValueError):
                list(merge(*args))

    def test_silence_and_unknown_only(self):
        self.assertEqual(list(merge([0, -1, 0], 256, 10)), [])

    def test_exhaustive_against_speech_index_grouping(self):
        for size in range(1, 10):
            for bits in itertools.product((0, 1), repeat=size):
                for hop in (160, 256):
                    step = hop // 16
                    for delay in (10, 30, 32, 100):
                        groups = []
                        for i, bit in enumerate(bits):
                            if not bit:
                                continue
                            if not groups or (i - groups[-1][-1] - 1) * step >= delay:
                                groups.append([])
                            groups[-1].append(i)
                        expected = []
                        for group in groups:
                            end = (group[-1] + 1) * step
                            confirm = end + ((delay + step - 1) // step) * step
                            ok = confirm <= size * step
                            expected.append(dict(start_ms=group[0] * step, end_ms=end,
                                                 confirmed_ms=confirm if ok else None,
                                                 reason="silence" if ok else "eof"))
                        self.assertEqual(list(merge(bits, hop, delay)), expected)

    def test_cli(self):
        def run(file):
            return subprocess.run([sys.executable, "-B", "segments.py", file, "--hop", "160",
                                   "--silence-ms", "30"], cwd=HERE, capture_output=True)
        result = run("frames.txt")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(json.loads(result.stdout)), 2)
        self.assertEqual(run("missing.txt").returncode, 2)


if __name__ == "__main__":
    unittest.main()
