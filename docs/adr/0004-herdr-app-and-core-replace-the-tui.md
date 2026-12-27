# 4. The Herdr app and herdr-core replace the herdr TUI

Status: accepted
Date: 2026-12-22
Supersedes: 0003
Amended by: 0005 (installing herdr-core and lingering)
Amended by: 0006

## Context

On the Mac the Herdr app (`herdr-app`, with herdr-core `hc` underneath) has
replaced the herdr TUI. On the Pi, herdr-core runs the terminals and agents,
and the iPad Herdr app connects to it remotely. The TUI is no longer used on
either machine.

What that leaves, checked on the Mac with Herdr app core 0.1.23:

- The app sets `HC_TERMINAL_ID` and `HC_SCOPE` in its terminals, not
  `HERDR_TAB_ID`. The herdr-tab-label plugin (ADR 0003), the fish tab label
  and herdr's Claude integration hook all skip themselves without it.
- The app does not read the TUI's `config.toml`. Its own config lives in
  `~/.config/herdr-app`, which Herdr mostly rewrites on every start. The
  files that are the user's own are `settings.json` and any theme added to
  `themes/`.
- Herdr saves `settings.json` by writing through a symlink, and loads a
  symlinked theme, though it reads themes only at start.
- An untouched `keys.json` is Herdr's default, and Herdr replaces it with
  the current shortcuts on upgrade.
- The app adds a remote machine with `hc machine add <target>`, which can
  copy herdr-core there (`--install`), and updates remote cores from
  Settings → Machines.

## Decision

Remove the herdr TUI and the herdr-tab-label plugin from the repo, the Mac
and the Pi. Track the Herdr app's `settings.json` and
`themes/tokyo-night.json` in `herdr-app/` and link them on macOS.

herdr-core on the Pi is installed once with `hc machine add <pi> --install`
from the Mac and kept current by the app; `deploy.py` does not install it.
systemd lingering, which keeps herdr-core's agents running after the last
SSH session closes, is a manual step in the README, because only machines
reached remotely need it.

## Alternatives

| Alternative                                | Why not                                                                  |
| ------------------------------------------ | ------------------------------------------------------------------------ |
| Keep the TUI on the Pi                     | herdr-core does that job now, and the iPad app connects to it            |
| Pin herdr-core in `deploy.py` (ADR 0002)   | Competes with the app's own core updates from Settings → Machines        |
| Track `keys.json` too                      | It is Herdr's default; linked, every app upgrade would dirty the repo    |
| Enable lingering in `deploy.py`            | Only some machines need it                                               |

## Consequences

- ADR 0003 is superseded.
- ADR 0002's herdr row no longer applies; its decision still holds for
  bandwhich and the Nerd Font.
- The open backlog item for showing the Claude model in herdr's sidebar is
  dropped: it was built on the TUI's sidebar.
