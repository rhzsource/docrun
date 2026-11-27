from textwrap import dedent

from docrun.parser import Kind, parse


def md(text: str) -> str:
    return dedent(text).lstrip("\n")


def test_picks_shell_blocks_and_ignores_others() -> None:
    blocks = parse(md("""
        # Title

        ```python
        print("no")
        ```

        ```bash
        echo one
        echo two
        ```

        ```
        plain
        ```

        ~~~sh
        echo three
        ~~~
    """))

    assert [(b.kind, b.language, b.line, b.source) for b in blocks] == [
        (Kind.SCRIPT, "bash", 8, "echo one\necho two"),
        (Kind.SCRIPT, "sh", 17, "echo three"),
    ]


def test_session_steps_with_expected_output() -> None:
    [block] = parse(md("""
        ```console
        $ echo hi
        hi

        $ true
        $ printf 'a\\nb\\n'
        a
        b
        ```
    """))

    assert block.kind is Kind.SESSION
    assert [(s.command, s.expected, s.line) for s in block.steps] == [
        ("echo hi", ("hi",), 2),
        ("true", (), 5),
        ("printf 'a\\nb\\n'", ("a", "b"), 6),
    ]


def test_session_line_continuation() -> None:
    [block] = parse(md("""
        ```console
        $ echo one \\
        > two
        one two
        ```
    """))

    [step] = block.steps
    assert step.command == "echo one \\\ntwo"
    assert step.expected == ("one two",)


def test_skip_via_flag_or_comment() -> None:
    blocks = parse(md("""
        ```bash skip
        rm -rf /
        ```

        <!-- docrun: skip -->
        ```bash
        pip install thing
        ```

        <!-- docrun: skip -->

        Some prose resets the marker.

        ```bash
        echo runs
        ```
    """))

    assert [b.skip for b in blocks] == [True, True, False]


def test_longer_fences_and_indentation() -> None:
    blocks = parse(md("""
        ````bash
        echo '```'
        ````

          ```sh
          echo indented
          ```
    """))

    assert [b.source for b in blocks] == ["echo '```'", "echo indented"]


def test_unclosed_fence_runs_to_end() -> None:
    [block] = parse("```bash\necho a\necho b")
    assert block.source == "echo a\necho b"


def test_info_string_is_case_insensitive() -> None:
    [block] = parse("```Console\n$ ls\n```")
    assert block.kind is Kind.SESSION
