"""Merge short gaps in a 16 kHz VAD frame log."""

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Iterable, Iterator

FRAME = re.compile(r"\[(\d+)\]\s+([0-9.eE+-]+),\s*(-1|0|1)")


def read_flags(lines: Iterable[str]) -> Iterator[int]:
    expected = 0
    for line_no, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        match = FRAME.fullmatch(raw.strip())
        if not match or int(match[1]) != expected:
            raise ValueError(f"line {line_no}: expected frame [{expected}]")
        score, flag = float(match[2]), int(match[3])
        if not math.isfinite(score) or not (score < 0 if flag == -1 else 0 <= score <= 1):
            raise ValueError(f"line {line_no}: invalid score")
        # 概率文本经过舍入。沿用原始帧标记，避免在阈值附近重新判错。
        yield flag
        expected += 1
    if not expected:
        raise ValueError("empty frame log")


def merge(flags: Iterable[int], hop: int, silence_ms: int) -> Iterator[dict]:
    if hop not in (160, 256) or type(silence_ms) is not int or silence_ms <= 0:
        raise ValueError("expected hop 160/256 and positive integer silence_ms")
    step = hop // 16
    start = end = None
    for i, flag in enumerate(flags):
        if flag not in (-1, 0, 1):
            raise ValueError(f"invalid flag at frame {i}")
        now = (i + 1) * step
        if flag == 1:
            if start is None:
                start = i * step
            end = now
        elif start is not None:
            # 最后语音帧的右端点与静音达到门槛的时刻分开保存。
            if flag == 0 and now - end < silence_ms:
                continue
            yield {"start_ms": start, "end_ms": end,
                   "confirmed_ms": now if flag == 0 else None,
                   "reason": "silence" if flag == 0 else "unknown"}
            start = None
    if start is not None:
        # 文件结束不补静音，不把未确认尾段当成已检测到的停顿。
        yield {"start_ms": start, "end_ms": end, "confirmed_ms": None, "reason": "eof"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path)
    parser.add_argument("--hop", type=int, choices=(160, 256), required=True)
    parser.add_argument("--silence-ms", type=int, default=100)
    args = parser.parse_args()
    try:
        with args.frames.open(encoding="utf-8-sig") as stream:
            spans = list(merge(read_flags(stream), args.hop, args.silence_ms))
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(spans))
    return 0


if __name__ == "__main__":
    sys.exit(main())
