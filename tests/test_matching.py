import pytest

from docrun.matching import diff, matches, normalize


def test_normalize_strips_trailing_space_and_blank_lines() -> None:
    assert normalize("a  \r\nb\n\n\n") == ["a", "b"]
    assert normalize("") == []


@pytest.mark.parametrize(
    ("expected", "actual", "ok"),
    [
        (["a", "b"], ["a", "b"], True),
        (["a", "b"], ["a", "c"], False),
        (["a"], ["a", "b"], False),
        (["a", "..."], ["a", "b", "c"], True),
        (["...", "c"], ["a", "b", "c"], True),
        (["a", "...", "c"], ["a", "c"], True),
        (["a", "...", "c"], ["a", "x", "y", "c"], True),
        (["a", "...", "c"], ["a", "x", "y"], False),
        (["..."], [], True),
        (["Moved ... files."], ["Moved 12 files."], True),
        (["v..."], ["v1.2.3"], True),
        (["...done"], ["all done"], True),
        (["a...b...c"], ["a1b2c"], True),
        (["a...b...c"], ["a1c2b"], False),
        (["ab...ba"], ["aba"], False),
    ],
)
def test_matches(expected: list[str], actual: list[str], ok: bool) -> None:
    assert matches(expected, actual) is ok


def test_diff_shows_both_sides() -> None:
    lines = diff(["hello"], ["hallo"])
    assert "-hello" in lines
    assert "+hallo" in lines
