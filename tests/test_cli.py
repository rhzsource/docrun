from pathlib import Path

import pytest

from docrun.cli import EXIT_FAILED, EXIT_OK, EXIT_USAGE, main

Capture = pytest.CaptureFixture[str]

GOOD = """# Demo

```bash
echo setup > marker.txt
```

```console
$ cat marker.txt
setup
```

<!-- docrun: skip -->
```bash
pip install something-huge
```
"""

BAD = """```console
$ echo actual
expected
```

```bash
echo after
```
"""


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_run_passes(tmp_path: Path, capsys: Capture) -> None:
    doc = write(tmp_path, "README.md", GOOD)

    assert main(["run", str(doc)]) == EXIT_OK

    out = capsys.readouterr().out
    assert f"PASS  {doc}:4  bash" in out
    assert f"PASS  {doc}:8  console" in out
    assert f"SKIP  {doc}:14  bash" in out
    assert "2 passed, 0 failed, 1 skipped." in out


def test_run_reports_failures(tmp_path: Path, capsys: Capture) -> None:
    doc = write(tmp_path, "README.md", BAD)

    assert main(["run", str(doc)]) == EXIT_FAILED

    out = capsys.readouterr().out
    assert f"FAIL  {doc}:2  console" in out
    assert "$ echo actual" in out
    assert "| -expected" in out
    assert "| +actual" in out
    assert "1 passed, 1 failed." in out


def test_fail_fast_stops_early(tmp_path: Path, capsys: Capture) -> None:
    doc = write(tmp_path, "README.md", BAD)

    assert main(["run", str(doc), "-x"]) == EXIT_FAILED
    assert "0 passed, 1 failed." in capsys.readouterr().out


def test_cwd_option(tmp_path: Path, capsys: Capture) -> None:
    work = tmp_path / "work"
    work.mkdir()
    doc = write(tmp_path, "README.md", "```bash\ntouch created\n```")

    assert main(["run", str(doc), "--cwd", str(work)]) == EXIT_OK
    assert (work / "created").exists()
    assert not (tmp_path / "created").exists()


def test_list_does_not_execute(tmp_path: Path, capsys: Capture) -> None:
    doc = write(tmp_path, "README.md", GOOD)

    assert main(["list", str(doc)]) == EXIT_OK

    out = capsys.readouterr().out
    assert "$ echo setup > marker.txt" in out
    assert "$ cat marker.txt" in out
    assert f"skip  {doc}:14  bash" in out
    assert "3 blocks found." in out
    assert not (tmp_path / "marker.txt").exists()


def test_missing_file(tmp_path: Path, capsys: Capture) -> None:
    assert main(["run", str(tmp_path / "nope.md")]) == EXIT_USAGE
    assert "cannot read" in capsys.readouterr().err


def test_missing_shell(tmp_path: Path, capsys: Capture) -> None:
    doc = write(tmp_path, "README.md", GOOD)
    assert main(["run", str(doc), "--shell", "no-such-shell-xyz"]) == EXIT_USAGE
    assert "shell not found" in capsys.readouterr().err


@pytest.mark.parametrize("timeout", ["0", "-1", "abc"])
def test_invalid_timeout(tmp_path: Path, timeout: str) -> None:
    doc = write(tmp_path, "README.md", GOOD)
    with pytest.raises(SystemExit) as exc:
        main(["run", str(doc), "--timeout", timeout])
    assert exc.value.code == EXIT_USAGE
