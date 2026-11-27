# docrun

[![CI](https://github.com/rhzsource/docrun/actions/workflows/ci.yml/badge.svg)](https://github.com/rhzsource/docrun/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Your README says `mytool --version` prints `1.2.0`. It printed that two releases ago. The install snippet references a flag you renamed. Nobody noticed, because nobody tests documentation.

`docrun` does. It pulls the shell examples out of your Markdown, runs them, and checks that the output still matches what the docs claim.

```text
$ docrun run README.md
SKIP  README.md:4  bash
PASS  README.md:8  console  0.0s
FAIL  README.md:15  console  0.0s
      $ ls missing-dir
      output differs
      | --- expected
      | +++ actual
      | @@ -1 +1 @@
      | -ls: missing-dir: No such file or directory
      | +ls: cannot access 'missing-dir': No such file or directory

1 passed, 1 failed, 1 skipped.
```

No dependencies beyond the Python standard library.

## What gets run

**Scripts** — blocks tagged `bash`, `sh`, `shell` or `zsh` run as a single script with `-e`, so the first failing line fails the block. `cd` and variables carry over between lines of the same block.

````markdown
```bash
mkdir build && cd build
cmake .. && make
```
````

**Sessions** — blocks tagged `console`, `shell-session` or `terminal` are read like a terminal transcript. Lines starting with `$ ` are commands; the lines below each command are its expected output, compared after trimming trailing whitespace.

````markdown
```console
$ mytool greet Ada
Hello, Ada!
$ mytool --version
mytool ...
```
````

- `...` on its own line matches any number of lines, including none.
- `...` inside a line matches any text: `Moved ... files.`, `v...`.
- A command with no expected output must exit with code `0`. A command with expected output is judged by its output alone, so you can document errors too.
- Commands ending in `\` continue on the next line (an optional leading `> ` is stripped).
- stdout and stderr are merged, the way you'd see them in a terminal.

Each `$` command runs in a fresh shell, in the same working directory.

Anything else (`python`, `text`, untagged blocks) is ignored.

## Skipping blocks

Some examples shouldn't run in a test: installs, deploys, anything destructive. Mark them either way:

````markdown
```bash skip
pip install mytool
```

<!-- docrun: skip -->
```bash
rm -rf ~/.cache/mytool
```
````

The HTML comment is invisible on GitHub. It applies to the next code block, as long as there is no other text in between.

## Installation

Requires Python 3.11+ and a POSIX shell. On Windows, install [Git for Windows](https://gitforwindows.org/); its `bash` is found automatically.

```bash skip
git clone https://github.com/rhzsource/docrun.git
cd docrun
pip install .
```

## Usage

```text
docrun run  FILE... [--cwd DIR] [--timeout SECONDS] [--shell PATH] [-x]
docrun list FILE...
```

| Option | Description |
| --- | --- |
| `--cwd DIR` | Working directory for all blocks. Default: the directory of each Markdown file. |
| `--timeout SECONDS` | Limit per script block or per session command. Default: `60`. |
| `--shell PATH` | Shell to use. Default: `bash`, falling back to `sh`. Also settable with `DOCRUN_SHELL`. |
| `-x`, `--fail-fast` | Stop at the first failure. |

`list` prints every block and command that `run` would execute, without executing anything. Start there on a README you don't fully trust.

Commands run with `NO_COLOR=1` and `TERM=dumb` so that colored output doesn't break comparisons.

Exit codes: `0` everything passed, `1` at least one block failed, `2` invalid usage.

## In CI

```yaml
- run: pip install git+https://github.com/rhzsource/docrun.git
- run: docrun run README.md docs/*.md
```

Run it after your project is installed, so the examples exercise the real thing.

## Development

```bash skip
pip install -e ".[dev]"
pytest
```

## License

[MIT](LICENSE)
