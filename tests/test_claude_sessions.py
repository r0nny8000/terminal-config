"""
Runs the hook and boot commands of remote/claude-sessions.py against a temporary
home with fake hc and systemctl, so no real terminal or Claude session is
touched and the shutdown state can be chosen.
"""

import importlib.util
import io
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "remote" / "claude-sessions.py"


def fake_command(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


class Machine:
    def __init__(self, tmp_path, monkeypatch):
        self.home = tmp_path
        self.monkeypatch = monkeypatch
        self.hc_log = tmp_path / "hc.log"
        self.project = tmp_path / "project"
        self.project.mkdir()
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("PATH", f"{tmp_path}/bin:/usr/bin:/bin")
        monkeypatch.setenv("HC_TERMINAL_ID", "t1")
        fake_command(tmp_path / ".local/bin/hc", f'echo "$*" >> {self.hc_log}')
        self.system_state("running")
        spec = importlib.util.spec_from_file_location("claude_sessions", SCRIPT)
        self.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.script)
        monkeypatch.setattr(self.script, "wait_for_network", lambda: None)

    def system_state(self, state):
        fake_command(self.home / "bin/systemctl", f"echo '{state}'")

    def hook(self, command, session="one", **event):
        transcript = self.home / f"{session}.jsonl"
        event = {
            "session_id": session,
            "cwd": str(self.project),
            "transcript_path": str(transcript),
            **event,
        }
        self.monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
        self.script.main([command])

    def start(self, session="one", source="startup", **event):
        (self.home / f"{session}.jsonl").touch()
        self.hook("save", session, source=source, **event)

    def end(self, session="one", reason="prompt_input_exit"):
        self.hook("forget", session, reason=reason)

    def reboot_and_restore(self):
        self.system_state("running")
        self.monkeypatch.setattr(self.script, "boot_id", lambda: "next-boot")
        self.restore()

    def restore(self):
        self.hc_log.write_text("")
        self.script.main(["restore"])
        return self.resumed()

    def resumed(self):
        return [line for line in self.hc_log.read_text().splitlines() if "run" in line]


@pytest.fixture
def machine(tmp_path, monkeypatch):
    return Machine(tmp_path, monkeypatch)


def test_open_session_is_resumed_in_its_folder_after_a_reboot(machine):
    machine.start()
    machine.reboot_and_restore()
    assert machine.resumed() == [
        f"run --bg --cwd {machine.project} fish -C cc --resume=one"
    ]


def test_closed_session_stays_closed(machine):
    machine.start("one")
    machine.start("two")
    machine.end("one")
    machine.reboot_and_restore()
    assert len(machine.resumed()) == 1
    assert "--resume=two" in machine.resumed()[0]


def test_session_ended_by_the_shutdown_is_resumed(machine):
    machine.start()
    machine.system_state("stopping")
    machine.end(reason="other")
    machine.reboot_and_restore()
    assert len(machine.resumed()) == 1


def test_session_is_kept_when_systemd_no_longer_answers(machine):
    machine.start()
    machine.system_state("")
    machine.end(reason="other")
    machine.reboot_and_restore()
    assert len(machine.resumed()) == 1


@pytest.mark.parametrize("state", ["running", "degraded", "starting"])
def test_terminal_closed_in_herdr_stays_closed(machine, state):
    machine.start()
    machine.system_state(state)
    machine.end(reason="other")
    machine.reboot_and_restore()
    assert machine.resumed() == []


def test_exit_during_shutdown_stays_closed(machine):
    machine.start()
    machine.system_state("stopping")
    machine.end(reason="prompt_input_exit")
    machine.reboot_and_restore()
    assert machine.resumed() == []


def test_session_outside_hc_is_not_saved(machine):
    machine.monkeypatch.delenv("HC_TERMINAL_ID")
    machine.start()
    machine.reboot_and_restore()
    assert machine.resumed() == []


def test_compaction_keeps_the_folder_the_session_started_in(machine):
    machine.start()
    machine.start(source="compact", cwd="/somewhere/else")
    machine.reboot_and_restore()
    assert f"--cwd {machine.project} " in machine.resumed()[0]


def test_restore_twice_in_one_boot_does_not_duplicate(machine):
    machine.start()
    machine.reboot_and_restore()
    machine.start(source="resume")
    assert machine.restore() == []


def test_missing_folder_does_not_stop_the_others(machine):
    machine.start("one", cwd=str(machine.home / "deleted"))
    machine.start("two")
    machine.reboot_and_restore()
    assert len(machine.resumed()) == 1
    assert "--resume=two" in machine.resumed()[0]


def test_session_without_a_message_is_dropped(machine):
    machine.start()
    (machine.home / "one.jsonl").unlink()
    machine.reboot_and_restore()
    assert machine.resumed() == []


def test_hc_is_started_even_with_nothing_to_restore(machine):
    machine.restore()
    assert machine.hc_log.read_text() == "ls\n"
