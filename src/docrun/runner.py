from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from docrun.matching import diff, matches, normalize
from docrun.parser import Block, Kind, Step

WINDOWS_BASH_LOCATIONS = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Git" / "bin" / "bash.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "bin" / "bash.exe",
)


class ShellNotFound(Exception):
    pass


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"


@dataclass
class Failure:
    reason: str
    command: str | None = None
    details: list[str] = field(default_factory=list)


@dataclass
class Result:
    block: Block
    status: Status
    duration: float = 0.0
    failure: Failure | None = None


@dataclass(frozen=True)
class Runner:
    shell: str
    cwd: Path
    timeout: float = 60.0

    def run(self, block: Block) -> Result:
        if block.skip:
            return Result(block, Status.SKIP)

        started = time.perf_counter()
        failure = self._run_script(block) if block.kind is Kind.SCRIPT else self._run_session(block)
        elapsed = time.perf_counter() - started
        return Result(block, Status.FAIL if failure else Status.PASS, elapsed, failure)

    def _run_script(self, block: Block) -> Failure | None:
        outcome = self._execute(block.source, errexit=True)
        if isinstance(outcome, Failure):
            return outcome
        code, output = outcome
        if code != 0:
            return Failure(f"exited with code {code}", details=_tail(output))
        return None

    def _run_session(self, block: Block) -> Failure | None:
        for step in block.steps:
            failure = self._run_step(step)
            if failure is not None:
                return failure
        return None

    def _run_step(self, step: Step) -> Failure | None:
        outcome = self._execute(step.command, errexit=False)
        if isinstance(outcome, Failure):
            outcome.command = step.command
            return outcome
        code, output = outcome
        actual = normalize(output)

        if step.expected:
            if matches(step.expected, actual):
                return None
            return Failure("output differs", step.command, diff(step.expected, actual))
        if code != 0:
            return Failure(f"exited with code {code}", step.command, _tail(output))
        return None

    def _execute(self, script: str, *, errexit: bool) -> tuple[int, str] | Failure:
        args = [self.shell, "-e", "-c", script] if errexit else [self.shell, "-c", script]
        try:
            completed = subprocess.run(
                args,
                cwd=self.cwd,
                env=_environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return Failure(f"timed out after {self.timeout:g}s")
        except OSError as exc:
            return Failure(f"could not start shell: {exc}")
        return completed.returncode, completed.stdout.decode("utf-8", errors="replace")


def find_shell(preferred: str | None = None) -> str:
    candidates = [preferred, os.environ.get("DOCRUN_SHELL")]
    for candidate in filter(None, candidates):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
        raise ShellNotFound(f"shell not found: {candidate}")

    if sys.platform == "win32":
        for location in WINDOWS_BASH_LOCATIONS:
            if location.is_file():
                return str(location)

    for name in ("bash", "sh"):
        resolved = shutil.which(name)
        if resolved:
            return resolved
    raise ShellNotFound("no bash or sh found; on Windows install Git for Windows or pass --shell")


def _environment() -> dict[str, str]:
    env = dict(os.environ)
    env.update({"NO_COLOR": "1", "TERM": "dumb", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    env.pop("FORCE_COLOR", None)
    return env


def _tail(output: str, limit: int = 15) -> list[str]:
    lines = normalize(output)
    if len(lines) <= limit:
        return lines
    return [f"... ({len(lines) - limit} more lines)", *lines[-limit:]]
