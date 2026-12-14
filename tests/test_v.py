"""
Sources fish/functions/v.fish in a clean fish whose PATH holds only fake nvim
and fzf, so the tests never open an editor or a picker.
"""

import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "fish" / "functions" / "v.fish"
FISH = shutil.which("fish")

# Each fake appends its name and every argument in brackets to $FAKE_LOG, so a
# file name with spaces shows whether it arrived as one argument or several.
# fzf prints $FAKE_FZF_PICK, or exits 130 like a cancelled fzf when that is empty.
FAKES = {
    "nvim": """#!/bin/sh
{ printf 'nvim'; for a in "$@"; do printf ' [%s]' "$a"; done; echo; } >> "$FAKE_LOG"
""",
    "fzf": """#!/bin/sh
{ printf 'fzf'; for a in "$@"; do printf ' [%s]' "$a"; done; echo; } >> "$FAKE_LOG"
test -n "$FAKE_FZF_PICK" || exit 130
printf '%s\\n' "$FAKE_FZF_PICK"
""",
}


def run(tmp_path, args="", pick=""):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in FAKES.items():
        fake = bin_dir / name
        fake.write_text(body)
        fake.chmod(0o755)

    log = tmp_path / "calls.log"
    env = {
        "PATH": str(bin_dir),
        "HOME": str(tmp_path),
        "FAKE_LOG": str(log),
        "FAKE_FZF_PICK": pick,
    }
    result = subprocess.run(
        [FISH, "--no-config", "-c", f"source {SCRIPT}; v {args}"],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return result, calls


def test_bare_v_opens_the_picked_file(tmp_path):
    result, calls = run(tmp_path, pick="notes.md")
    assert result.returncode == 0, result.stderr
    assert calls == ["fzf", "nvim [notes.md]"]


def test_bare_v_keeps_a_picked_name_with_spaces_as_one_argument(tmp_path):
    result, calls = run(tmp_path, pick="my notes.md")
    assert result.returncode == 0, result.stderr
    assert calls == ["fzf", "nvim [my notes.md]"]


def test_bare_v_cancelled_fzf_opens_nothing_and_fails(tmp_path):
    result, calls = run(tmp_path, pick="")
    assert result.returncode != 0
    assert calls == ["fzf"]


def test_v_with_arguments_passes_them_to_nvim_without_fzf(tmp_path):
    cases = {
        "a.txt b.txt": "nvim [a.txt] [b.txt]",
        "-R a.txt": "nvim [-R] [a.txt]",
        "+10 a.txt": "nvim [+10] [a.txt]",
    }
    for i, (args, expected) in enumerate(cases.items()):
        sub = tmp_path / str(i)
        sub.mkdir()
        result, calls = run(sub, args=args, pick="unused.md")
        assert result.returncode == 0, result.stderr
        assert calls == [expected], args
