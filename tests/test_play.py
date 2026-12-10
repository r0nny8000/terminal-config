"""
Sources fish/functions/play.fish in a clean fish whose PATH holds only fake mpv
and fzf, so the tests never play audio or touch the network and prove the
function needs no other external command. The listen key is the fake test-key;
never put the real one here.
"""

import shutil
import subprocess
from pathlib import Path

FUNCTIONS = Path(__file__).parent.parent / "fish" / "functions"
SCRIPT = FUNCTIONS / "play.fish"
CHANNELS = FUNCTIONS / "play.channels"
FISH = shutil.which("fish")

URL = "https://listen.di.fm/premium_high/{}.pls?listen_key=test-key"

# Each fake appends its name and arguments to $FAKE_LOG. fzf also saves what it
# was given on stdin, then prints the input line whose slug is $FAKE_FZF_PICK,
# or exits 130 like a cancelled fzf when that is empty.
FAKES = {
    "mpv": """#!/bin/sh
echo "mpv $*" >> "$FAKE_LOG"
""",
    "fzf": """#!/bin/sh
echo "fzf $*" >> "$FAKE_LOG"
while IFS= read -r line; do printf '%s\\n' "$line"; done > "$FAKE_FZF_INPUT"
test -n "$FAKE_FZF_PICK" || exit 130
while IFS= read -r line; do
    case "$line" in
        "$FAKE_FZF_PICK	"*) printf '%s\\n' "$line"; exit 0 ;;
    esac
done < "$FAKE_FZF_INPUT"
exit 1
""",
}


def run(tmp_path, *args, pick="", key="test-key"):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in FAKES.items():
        fake = bin_dir / name
        fake.write_text(body)
        fake.chmod(0o755)

    log = tmp_path / "calls.log"
    fzf_input = tmp_path / "fzf-input"
    env = {
        "PATH": str(bin_dir),
        "HOME": str(tmp_path),
        "FAKE_LOG": str(log),
        "FAKE_FZF_INPUT": str(fzf_input),
        "FAKE_FZF_PICK": pick,
    }
    if key is not None:
        env["DIFM_LISTEN_KEY"] = key
    command = f"source {SCRIPT}; play " + " ".join(args)
    result = subprocess.run(
        [FISH, "--no-config", "-c", command],
        env=env,
        capture_output=True,
        text=True,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    given = fzf_input.read_text() if fzf_input.exists() else None
    return result, calls, given


def mpv_call(slug):
    return f"mpv --no-video {URL.format(slug)}"


def test_slug_plays_that_channel(tmp_path):
    for i, slug in enumerate(("trance", "deephouse")):
        sub = tmp_path / str(i)
        sub.mkdir()
        result, calls, _ = run(sub, slug)
        assert result.returncode == 0, result.stderr
        assert calls == [mpv_call(slug)]


def test_words_are_joined_and_normalised(tmp_path):
    result, calls, _ = run(tmp_path, "deep", "house")
    assert result.returncode == 0, result.stderr
    assert calls == [mpv_call("deephouse")]


def test_name_matches_when_slug_differs(tmp_path):
    for i, words in enumerate((("edm", "hits"), ("EDM",))):
        sub = tmp_path / str(i)
        sub.mkdir()
        result, calls, _ = run(sub, *words)
        assert result.returncode == 0, result.stderr
        assert calls == [mpv_call("edm")]


def test_bare_play_picks_from_all_channels_in_fzf(tmp_path):
    result, calls, given = run(tmp_path, pick="ambient")
    assert result.returncode == 0, result.stderr
    assert given == CHANNELS.read_text()
    assert len(calls) == 2
    fzf = calls[0].split()
    assert fzf[0] == "fzf"
    assert "--with-nth=2" in fzf
    assert not any(arg.startswith("--color") for arg in fzf)
    assert calls[1] == mpv_call("ambient")


def test_no_match_opens_fzf_with_the_words_as_query(tmp_path):
    result, calls, given = run(tmp_path, "goa", pick="goapsy")
    assert result.returncode == 0, result.stderr
    assert given == CHANNELS.read_text()
    assert calls[0].startswith("fzf ")
    assert "--query=goa" in calls[0].split()
    assert calls[1] == mpv_call("goapsy")


def test_cancelled_fzf_plays_nothing(tmp_path):
    result, calls, _ = run(tmp_path)
    assert len(calls) == 1 and calls[0].startswith("fzf ")
    assert result.returncode != 0
    assert result.stdout == ""


def test_without_listen_key_errors_and_plays_nothing(tmp_path):
    result, calls, _ = run(tmp_path, "trance", key=None)
    assert result.returncode == 1
    assert result.stderr.startswith("play: ")
    assert "DIFM_LISTEN_KEY" in result.stderr
    assert calls == []


def test_help_follows_signal_speedtest_layout(tmp_path):
    result, calls, _ = run(tmp_path, "-h")
    assert result.returncode == 0
    assert calls == []
    lines = result.stdout.splitlines()
    assert lines[0].startswith("Usage: play")
    assert any(line.startswith("Runs: mpv --no-video ") for line in lines)
    assert "Options:" in lines
    assert lines[-1] == "  -h, --help  Show this help message and exit"


def test_channel_file_is_slug_tab_name_sorted_by_name():
    lines = CHANNELS.read_text().splitlines()
    assert len(lines) == 101
    rows = [line.split("\t") for line in lines]
    assert all(len(row) == 2 and row[0].isalnum() and row[0].islower() for row in rows)
    names = [row[1] for row in rows]
    assert names == sorted(names, key=str.lower)
    assert "listen_key" not in CHANNELS.read_text()
