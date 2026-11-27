from pathlib import Path

import pytest

from docrun.parser import parse
from docrun.runner import Runner, ShellNotFound, Status, find_shell


@pytest.fixture
def runner(tmp_path: Path) -> Runner:
    return Runner(shell=find_shell(), cwd=tmp_path, timeout=10)


def run_one(runner: Runner, markdown: str):
    [block] = parse(markdown)
    return runner.run(block)


def test_script_passes(runner: Runner) -> None:
    result = run_one(runner, "```bash\necho hello\nmkdir out && cd out && touch file\n```")
    assert result.status is Status.PASS
    assert (runner.cwd / "out" / "file").exists()


def test_script_stops_at_first_error(runner: Runner) -> None:
    result = run_one(runner, "```sh\necho before\nfalse\ntouch never\n```")

    assert result.status is Status.FAIL
    assert result.failure is not None
    assert result.failure.reason == "exited with code 1"
    assert "before" in result.failure.details
    assert not (runner.cwd / "never").exists()


def test_session_matching_output(runner: Runner) -> None:
    result = run_one(runner, "```console\n$ echo hi\nhi\n$ printf 'x\\ny\\nz\\n'\nx\n...\n```")
    assert result.status is Status.PASS


def test_session_output_mismatch_reports_diff(runner: Runner) -> None:
    result = run_one(runner, "```console\n$ echo hello\nhallo\n```")

    assert result.status is Status.FAIL
    assert result.failure is not None
    assert result.failure.command == "echo hello"
    assert result.failure.reason == "output differs"
    assert "-hallo" in result.failure.details
    assert "+hello" in result.failure.details


def test_session_failing_command_without_expected_output(runner: Runner) -> None:
    result = run_one(runner, "```console\n$ true\n$ exit 3\n```")

    assert result.status is Status.FAIL
    assert result.failure is not None
    assert result.failure.command == "exit 3"
    assert result.failure.reason == "exited with code 3"


def test_session_exit_code_ignored_when_output_documented(runner: Runner) -> None:
    result = run_one(runner, "```console\n$ echo oops; exit 2\noops\n```")
    assert result.status is Status.PASS


def test_stderr_is_part_of_output(runner: Runner) -> None:
    result = run_one(runner, "```console\n$ echo err >&2\nerr\n```")
    assert result.status is Status.PASS


def test_timeout(tmp_path: Path) -> None:
    runner = Runner(shell=find_shell(), cwd=tmp_path, timeout=0.5)
    result = run_one(runner, "```bash\nsleep 5\n```")

    assert result.status is Status.FAIL
    assert result.failure is not None
    assert result.failure.reason == "timed out after 0.5s"


def test_skipped_block_does_not_run(runner: Runner) -> None:
    result = run_one(runner, "```bash skip\ntouch should-not-exist\n```")

    assert result.status is Status.SKIP
    assert not (runner.cwd / "should-not-exist").exists()


def test_unknown_shell() -> None:
    with pytest.raises(ShellNotFound):
        find_shell("definitely-not-a-shell-xyz")
