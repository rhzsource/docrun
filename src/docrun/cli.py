from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from docrun import __version__
from docrun.parser import Block, Kind, parse
from docrun.runner import Result, Runner, ShellNotFound, Status, find_shell

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docrun",
        description="Run the shell examples in your Markdown docs and check they still work.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="execute code blocks and report failures")
    run.add_argument("files", type=Path, nargs="+", metavar="FILE")
    run.add_argument("--cwd", type=Path, help="working directory (default: each file's directory)")
    run.add_argument("--timeout", type=_positive, default=60.0, help="seconds per block or command (default: %(default)g)")
    run.add_argument("--shell", help="shell to use (default: bash, then sh)")
    run.add_argument("-x", "--fail-fast", action="store_true", help="stop at the first failure")

    listing = commands.add_parser("list", help="show which blocks would run")
    listing.add_argument("files", type=Path, nargs="+", metavar="FILE")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    documents: list[tuple[Path, list[Block]]] = []
    for path in args.files:
        try:
            documents.append((path, parse(path.read_text(encoding="utf-8"))))
        except (OSError, UnicodeDecodeError) as exc:
            print(f"docrun: cannot read {path}: {exc}", file=sys.stderr)
            return EXIT_USAGE

    if args.command == "list":
        return _list(documents)

    try:
        shell = find_shell(args.shell)
    except ShellNotFound as exc:
        print(f"docrun: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.cwd is not None and not args.cwd.is_dir():
        print(f"docrun: not a directory: {args.cwd}", file=sys.stderr)
        return EXIT_USAGE

    return _run(documents, shell, args.cwd, args.timeout, args.fail_fast)


def _list(documents: list[tuple[Path, list[Block]]]) -> int:
    total = 0
    for path, blocks in documents:
        for block in blocks:
            total += 1
            marker = "skip" if block.skip else "run "
            print(f"{marker}  {path}:{block.line}  {block.language}")
            for command in _commands(block):
                print(f"        $ {command}")
    print(f"\n{total} block{'s' if total != 1 else ''} found.")
    return EXIT_OK


def _run(
    documents: list[tuple[Path, list[Block]]],
    shell: str,
    cwd: Path | None,
    timeout: float,
    fail_fast: bool,
) -> int:
    counts: Counter[Status] = Counter()

    for path, blocks in documents:
        runner = Runner(shell=shell, cwd=(cwd or path.parent).resolve(), timeout=timeout)
        for block in blocks:
            result = runner.run(block)
            counts[result.status] += 1
            _report(path, result)
            if fail_fast and result.status is Status.FAIL:
                _summary(counts)
                return EXIT_FAILED

    _summary(counts)
    return EXIT_FAILED if counts[Status.FAIL] else EXIT_OK


def _report(path: Path, result: Result) -> None:
    timing = f"  {result.duration:.1f}s" if result.status is not Status.SKIP else ""
    print(f"{result.status}  {path}:{result.block.line}  {result.block.language}{timing}")

    failure = result.failure
    if failure is None:
        return
    if failure.command is not None:
        print(f"      $ {failure.command}")
    print(f"      {failure.reason}")
    for line in failure.details:
        print(f"      | {line}")


def _summary(counts: Counter[Status]) -> None:
    parts = [f"{counts[Status.PASS]} passed", f"{counts[Status.FAIL]} failed"]
    if counts[Status.SKIP]:
        parts.append(f"{counts[Status.SKIP]} skipped")
    print(f"\n{', '.join(parts)}.")


def _commands(block: Block) -> list[str]:
    if block.kind is Kind.SESSION:
        return [step.command for step in block.steps]
    return [line for line in block.source.splitlines() if line.strip()]


def _positive(text: str) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a number: {text}") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return value
