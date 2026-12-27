# 5. Optional remote setup: herdr-core at boot, Claude sessions resumed

Status: accepted
Date: 2026-12-26
Amends: 0004 (installing herdr-core and lingering)
Amended by: 0006

## Context

The agents on the Pi are used from the Claude app as well as the Herdr app.
After a reboot nothing started herdr-core until the Herdr app connected, and
the Claude sessions that had been open were gone, so the Claude app had
nothing to connect to.

Checked on the Pi with herdr-core 0.1.23 and Claude Code 2.1.358:

- herdr-core has no autostart of its own. Any `hc` command starts it, in its
  own systemd user unit.
- `hc keep` recovers a lost terminal with the resume command its program
  reports (OSC 7577). Claude Code reports none, so only a shell comes back.
- Claude runs its SessionEnd hook when a signal ends it, with the reason
  `other`, both for a closed terminal and for a shutdown.

ADR 0004 kept herdr-core and lingering out of `deploy.py`, because only
machines reached remotely need them.

## Decision

`deploy.py` sets up lingering, herdr-core and the boot service on Linux, but
only when run with `--data remote=yes`. herdr-core is installed when missing
and never pinned, so the Herdr app still updates it.

Claude's SessionStart and SessionEnd hooks keep one file per open session. At
boot a systemd user service starts herdr-core and runs `cc --resume` for each
file from an earlier boot. On the reason `other` the hook asks systemd whether
the system is up, and drops the file only if it is.

The hooks are added to `~/.claude/settings.json` by hand.

## Alternatives

| Alternative                            | Why not                                                                   |
| -------------------------------------- | ------------------------------------------------------------------------- |
| `hc keep`                              | Claude reports no resume command, so only an empty shell comes back       |
| Always set it up on Linux              | A desktop used directly needs neither herdr-core nor lingering            |
| Pin herdr-core like bandwhich          | Competes with the app's own updates (ADR 0004)                            |
| Let `deploy.py` edit `settings.json`   | Claude and the user both write that file                                  |

## Consequences

- Lingering is no longer a manual step.
- Work running at shutdown stops; only the conversation comes back.
- If Claude Code starts reporting a resume command, `hc keep` could replace
  the script and the hooks.
