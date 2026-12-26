#!/usr/bin/python3
"""Bring the Claude sessions open in herdr-core back after a reboot.

    claude-sessions save      Claude SessionStart hook: remember this session
    claude-sessions forget    Claude SessionEnd hook: it was closed, drop it
    claude-sessions restore   at boot: start hc, resume what was still open

`hc keep` cannot do this: it relies on the program reporting how to resume it,
and Claude Code does not.
"""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

SESSIONS = Path.home() / ".local/state/claude-sessions"
HC = Path.home() / ".local/bin/hc"


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def session_file(event):
    return SESSIONS / f"{event['session_id']}.json"


def save(event):
    # Only hc terminals are restored. A compaction fires the hook again, by
    # which time the session may have moved out of the folder it resumes from.
    if "HC_TERMINAL_ID" not in os.environ or event["source"] == "compact":
        return
    session = {
        "id": event["session_id"],
        "cwd": event["cwd"],
        "transcript": event["transcript_path"],
        "boot_id": boot_id(),
    }
    SESSIONS.mkdir(parents=True, exist_ok=True)
    session_file(event).write_text(json.dumps(session))


def forget(event):
    # Claude reports "other" when a signal ended it, both for a terminal closed
    # in Herdr and for a shutdown. Only systemd can tell the two apart.
    if event["reason"] == "other" and not system_is_up():
        return
    session_file(event).unlink(missing_ok=True)


def system_is_up():
    # Late in a shutdown systemctl may not get an answer at all, so anything but
    # a clear "up" counts as going down.
    result = subprocess.run(
        ["systemctl", "is-system-running"], capture_output=True, text=True
    )
    return result.stdout.strip() in ("running", "degraded", "starting")


def restore():
    subprocess.run([HC, "ls"], stdout=subprocess.DEVNULL)  # any command starts the core
    # A session saved during this boot is already running.
    waiting = [
        path
        for path in sorted(SESSIONS.glob("*.json"), key=lambda p: p.stat().st_mtime)
        if json.loads(path.read_text())["boot_id"] != boot_id()
    ]
    if not waiting:
        return
    wait_for_network()
    for path in waiting:
        session = json.loads(path.read_text())
        if not Path(session["transcript"]).exists():
            path.unlink()  # closed before its first message: nothing to resume
        elif not Path(session["cwd"]).is_dir():
            print(f"skipped {session['id']}: {session['cwd']} is missing", file=sys.stderr)
        else:
            # Through fish and cc, as when started by hand: fish's config puts
            # claude on PATH, and a shell remains when Claude exits.
            subprocess.run(
                [HC, "run", "--bg", "--cwd", session["cwd"],
                 "fish", "-C", f"cc --resume={session['id']}"]
            )


def wait_for_network():
    # A user service cannot order itself after the system's network-online.target.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            socket.create_connection(("api.anthropic.com", 443), timeout=5).close()
            return
        except OSError:
            time.sleep(2)


def main(args):
    if args == ["save"]:
        save(json.load(sys.stdin))
    elif args == ["forget"]:
        forget(json.load(sys.stdin))
    elif args == ["restore"]:
        restore()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
