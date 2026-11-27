from __future__ import annotations

import difflib
from collections.abc import Sequence
from functools import cache

ELLIPSIS = "..."


def normalize(output: str) -> list[str]:
    lines = [line.rstrip() for line in output.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def matches(expected: Sequence[str], actual: Sequence[str]) -> bool:
    expected = tuple(line.rstrip() for line in expected)
    actual = tuple(actual)

    @cache
    def step(i: int, j: int) -> bool:
        if i == len(expected):
            return j == len(actual)
        if expected[i].strip() == ELLIPSIS:
            return step(i + 1, j) or (j < len(actual) and step(i, j + 1))
        return j < len(actual) and _line_matches(expected[i], actual[j]) and step(i + 1, j + 1)

    return step(0, 0)


def _line_matches(expected: str, actual: str) -> bool:
    if ELLIPSIS not in expected:
        return expected == actual

    parts = expected.split(ELLIPSIS)
    if not actual.startswith(parts[0]) or not actual.endswith(parts[-1]):
        return False
    position = len(parts[0])
    limit = len(actual) - len(parts[-1])
    for part in parts[1:-1]:
        found = actual.find(part, position, limit)
        if found < 0:
            return False
        position = found + len(part)
    return position <= limit


def diff(expected: Sequence[str], actual: Sequence[str]) -> list[str]:
    return list(difflib.unified_diff(list(expected), list(actual), "expected", "actual", lineterm="", n=1))
