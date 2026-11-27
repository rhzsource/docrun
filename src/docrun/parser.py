from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

SCRIPT_LANGUAGES = frozenset({"bash", "sh", "shell", "zsh"})
SESSION_LANGUAGES = frozenset({"console", "shell-session", "terminal"})
SKIP_FLAGS = frozenset({"skip", "docrun:skip", "no-run", "norun"})

_FENCE = re.compile(r"^(?P<indent> {0,3})(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
_SKIP_COMMENT = re.compile(r"^\s*<!--\s*docrun:\s*skip\s*-->\s*$", re.IGNORECASE)
_PROMPT = "$ "


class Kind(StrEnum):
    SCRIPT = "script"
    SESSION = "session"


@dataclass(frozen=True)
class Step:
    command: str
    expected: tuple[str, ...]
    line: int


@dataclass(frozen=True)
class Block:
    kind: Kind
    language: str
    line: int
    source: str
    skip: bool = False
    steps: tuple[Step, ...] = field(default=())


def parse(text: str) -> list[Block]:
    lines = text.splitlines()
    blocks: list[Block] = []
    skip_next = False
    index = 0

    while index < len(lines):
        opening = _FENCE.match(lines[index])
        if opening is None:
            if _SKIP_COMMENT.match(lines[index]):
                skip_next = True
            elif lines[index].strip():
                skip_next = False
            index += 1
            continue

        fence = opening.group("fence")
        indent = len(opening.group("indent"))
        info = opening.group("info").strip().split()
        start = index + 1
        index = start
        while index < len(lines) and not _closes(lines[index], fence):
            index += 1
        body = [_dedent(line, indent) for line in lines[start:index]]
        index += 1

        block = _build(info, body, start + 1, skip_next)
        if block is not None:
            blocks.append(block)
        skip_next = False

    return blocks


def _closes(line: str, fence: str) -> bool:
    stripped = line.strip()
    return stripped.startswith(fence[0] * len(fence)) and set(stripped) == {fence[0]}


def _dedent(line: str, amount: int) -> str:
    removable = len(line) - len(line.lstrip(" "))
    return line[min(amount, removable):]


def _build(info: list[str], body: list[str], first_line: int, skip: bool) -> Block | None:
    if not info:
        return None

    language = info[0].lower()
    flags = {flag.lower() for flag in info[1:]}
    skip = skip or bool(flags & SKIP_FLAGS)
    source = "\n".join(body)

    if language in SCRIPT_LANGUAGES:
        return Block(Kind.SCRIPT, language, first_line, source, skip)
    if language in SESSION_LANGUAGES:
        return Block(Kind.SESSION, language, first_line, source, skip, _steps(body, first_line))
    return None


def _steps(body: list[str], first_line: int) -> tuple[Step, ...]:
    steps: list[Step] = []
    command: list[str] = []
    expected: list[str] = []
    line_no = 0

    def flush() -> None:
        if command:
            steps.append(Step("\n".join(command), tuple(_trim(expected)), line_no))

    continuing = False
    for offset, line in enumerate(body):
        if continuing:
            command.append(line[2:] if line.startswith("> ") else line)
            continuing = line.endswith("\\")
        elif line.startswith(_PROMPT) or line == _PROMPT.strip():
            flush()
            command = [line[len(_PROMPT):]]
            expected = []
            line_no = first_line + offset
            continuing = line.endswith("\\")
        elif command:
            expected.append(line)

    flush()
    return tuple(steps)


def _trim(lines: list[str]) -> list[str]:
    trimmed = [line.rstrip() for line in lines]
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    return trimmed
