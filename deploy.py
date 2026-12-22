"""
Installs the terminal tools, links this repo into ~/.config/fish and makes fish
the login shell. Safe to re-run: it completes whatever is missing.

    pyinfra @local deploy.py              # this machine
    pyinfra @local deploy.py --dry        # show what would change, touch nothing
    pyinfra username@pi.local deploy.py   # a machine over SSH
"""

import json
import re
from io import StringIO
from pathlib import Path

from pyinfra import host, logger
from pyinfra.api.exceptions import DeployError
from pyinfra.facts.deb import DebPackages
from pyinfra.facts.files import File, FileContents, Link
from pyinfra.facts.server import Arch, Command, Home, Kernel, User, Which
from pyinfra.operations import apt, brew, files, server

# One row per tool: what the fish functions call -> (homebrew formula, apt
# package). None means that platform cannot supply it, or already has it.
# Base-system tools (awk, sed, grep, find, perl, caffeinate, systemd-inhibit,
# xattr, qlmanage) are deliberately absent.
TOOLS = {
    # tool          homebrew        apt
    "fish":        ("fish",         "fish"),
    "curl":        (None,           "curl"),
    "git":         ("git",          "git"),
    "tig":         ("tig",          "tig"),
    "nvim":        ("neovim",       "neovim"),
    "tree":        ("tree",         "tree"),
    "lsd":         ("lsd",          "lsd"),
    "glow":        ("glow",         "glow"),
    "fzf":         ("fzf",          "fzf"),
    "mpv":         ("mpv",          "mpv"),
    "hostname":    (None,           "hostname"),
    "python":      (None,           "python-is-python3"),  # macOS: pyenv, see MANUAL
    "bat":         ("bat",          "bat"),                # apt installs it as batcat
    "cpu monitor": ("mactop",       "btop"),               # mactop is Apple Silicon only
    "sha256sum":   ("coreutils",    None),                 # gsha256sum; Debian has it
    "zoxide":      ("zoxide",       "zoxide"),             # trixie 0.9.7; 0.10.0 is in sid
    "bandwhich":   ("bandwhich",    None),                 # Debian: release archive, below
    "herdr":       ("herdr",        None),                 # Debian: release binary, below
    "cage":        (None,           "cage"),               # Wayland only, like foot
    "foot":        (None,           "foot"),
    "foot themes": (None,           "foot-themes"),        # foot.ini includes tokyonight-night
    "wl-copy":     (None,           "wl-clipboard"),       # herdr copies through it under Wayland
}

# macOS apps and fonts, which Homebrew ships as casks rather than formulae.
CASKS = [
    "ghostty",                 # the Mac's terminal; foot is Linux only
    "font-0xproto-nerd-font",  # ghostty/config uses 0xProto Nerd Font Mono
]

# No package manager has these: reported, never installed.
MANUAL = {
    "claude":  "https://claude.com/claude-code",
    "python":  "https://github.com/pyenv/pyenv",
}

# Debian stable has no bandwhich (sid only), so take the release binary.
BANDWHICH = "0.23.1"
BANDWHICH_URL = (
    "https://github.com/imsnif/bandwhich/releases/download/"
    f"v{BANDWHICH}/bandwhich-v{BANDWHICH}-{{arch}}-unknown-linux-gnu.tar.gz"
)

# Debian has no herdr package; the release ships a static binary per arch.
HERDR = "0.9.5"
HERDR_URL = (
    "https://github.com/herdrdev/herdr/releases/download/"
    f"v{HERDR}/herdr-linux-{{arch}}"
)

# Debian packages no Nerd Font, so foot's font comes from the release archive
# that Homebrew's font-0xproto-nerd-font cask also downloads on macOS.
NERD_FONTS = "3.5.1"
PROTO_FONT_URL = (
    "https://github.com/ryanoasis/nerd-fonts/releases/download/"
    f"v{NERD_FONTS}/0xProto.tar.xz"
)

# What this repo owns inside ~/.config/fish. Everything else there — fish's own
# fish_variables and completion cache — belongs to the machine, not the repo.
ENTRIES = ("config.fish", "conf.d", "functions")

DEPLOY_DIR = Path(__file__).parent.resolve()

darwin = host.get_fact(Kernel) == "Darwin"
user = host.get_fact(User)
home = host.get_fact(Home)
sudo = user != "root"  # root needs none, and a bare container has none installed
config_home = host.get_fact(Command, command='echo "${XDG_CONFIG_HOME:-$HOME/.config}"')
fish_dir = f"{config_home}/fish"
data_home = host.get_fact(Command, command='echo "${XDG_DATA_HOME:-$HOME/.local/share}"')

if darwin:
    # command -v on the absolute paths too: brew is a symlink so a File fact
    # reports False, and an SSH shell may not have it on PATH at all.
    brew_bin = host.get_fact(
        Command,
        command="command -v brew || command -v /opt/homebrew/bin/brew "
        "|| command -v /usr/local/bin/brew || true",
    )
    if not brew_bin:
        raise DeployError("Homebrew is required on macOS, install it first: https://brew.sh")
    brew_dir = brew_bin.rsplit("/", 1)[0]
    brew_env = {"PATH": f"{brew_dir}:/usr/bin:/bin:/usr/sbin:/sbin"}
    # Keep the PATH entry, not the versioned Cellar path it resolves to, so a
    # Homebrew upgrade does not invalidate the passwd entry.
    fish_path = f"{brew_dir}/fish"
else:
    fish_path = "/usr/bin/fish"

# Under @local the links point into this checkout, so editing a function is live.
# Anywhere else the files have to be copied to the target first.
if host.name == "@local":
    link_base = str(DEPLOY_DIR / "fish")
else:
    link_base = f"{home}/.local/share/terminal-config"
    for entry in ENTRIES:
        src = DEPLOY_DIR / "fish" / entry
        dest = f"{link_base}/{entry}"
        if src.is_dir():
            files.sync(name=f"Copy {entry}", src=str(src), dest=dest, delete=True)
        else:
            files.put(name=f"Copy {entry}", src=str(src), dest=dest)

# --- links (first: a package failure must never cost a working config) -------

# force=True replaces the whole-repo symlink left by the old install.sh. An
# existing real directory is left alone, so fish_variables and the completion
# cache survive and stay out of the repo.
files.directory(name="Keep ~/.config/fish a real directory", path=fish_dir, force=True)

for entry in ENTRIES:
    files.link(
        name=f"Link {entry} into the repo",
        path=f"{fish_dir}/{entry}",
        target=f"{link_base}/{entry}",
        force=True,  # anything real there is moved to <path>.<timestamp>
    )

# config.fish sources this unconditionally. Create it only when nothing is there
# at all: it is usually a symlink to a synced file, and files.put would overwrite
# it while files.file(touch=True) raises OperationError on a symlink.
#
# ~/.config/fish may still be the whole-repo symlink the old install.sh left.
# files.directory above replaces it with an empty directory, but facts are
# gathered before any operation runs — so a config.local.fish seen *through*
# that link is one that is about to disappear. Treat it as absent.
#
# The fact is three-valued: a dict for a link, False for a path that exists and
# is not one, None for nothing there. Only the dict means replacement, so test
# truthiness — `is not None` also matches the real directory this leaves behind,
# and would overwrite the file on every later run.
fish_dir_replaced = bool(host.get_fact(Link, path=fish_dir))

local_config = f"{fish_dir}/config.local.fish"
if fish_dir_replaced or (
    host.get_fact(Link, path=local_config) is None
    and host.get_fact(File, path=local_config) is None
):
    files.put(
        name="Create an empty config.local.fish",
        src=StringIO(
            "# Secrets and machine-specific values; tool config goes in conf.d/.\n"
        ),
        dest=local_config,
    )

# The reverse direction for the machine's own files: links in the checkout make
# every fish config visible in one place, while the real files stay in
# ~/.config/fish, so a re-clone or `git clean -x` cannot take secrets with it.
# Both are gitignored. fish_variables may not exist until fish first starts; the
# link dangles until then, and fish writes through it rather than replacing it.
if host.name == "@local":
    for entry in ("config.local.fish", "fish_variables"):
        files.link(
            name=f"Link {entry} from the repo into ~/.config/fish",
            path=str(DEPLOY_DIR / "fish" / entry),
            target=f"{fish_dir}/{entry}",
        )

# Whole directories this repo owns under ~/.config, linked the same way as the
# fish entries. foot is Wayland only and Ghostty is the Mac's terminal.
config_dirs = ["ghostty"] if darwin else ["foot"]

for name in config_dirs:
    if host.name == "@local":
        target = str(DEPLOY_DIR / name)
    else:
        target = f"{link_base}/{name}"
        files.sync(name=f"Copy {name}", src=str(DEPLOY_DIR / name), dest=target, delete=True)
    files.link(
        name=f"Link ~/.config/{name} into the repo",
        path=f"{config_home}/{name}",
        target=target,
        force=True,  # anything real there is moved to <path>.<timestamp>
    )

# herdr keeps its sockets, logs and sessions next to its config, so only
# config.toml is the repo's; ~/.config/herdr stays a real directory, like fish's.
herdr_dir = f"{config_home}/herdr"
files.directory(name="Keep ~/.config/herdr a real directory", path=herdr_dir)

if host.name == "@local":
    herdr_target = str(DEPLOY_DIR / "herdr" / "config.toml")
else:
    herdr_target = f"{link_base}/herdr/config.toml"
    files.put(
        name="Copy herdr config.toml",
        src=str(DEPLOY_DIR / "herdr" / "config.toml"),
        dest=herdr_target,
    )
files.link(
    name="Link herdr config.toml into the repo",
    path=f"{herdr_dir}/config.toml",
    target=herdr_target,
    force=True,  # anything real there is moved to <path>.<timestamp>
)

# The Herdr app rewrites its guide, shipped themes and state files in
# ~/.config/herdr-app on every start, so only the files that are the user's
# own are the repo's. keys.json is left out: Herdr replaces an untouched one
# on upgrade. Herdr saves settings.json by writing through the link.
if darwin:
    herdr_app_dir = f"{config_home}/herdr-app"
    files.directory(
        name="Keep ~/.config/herdr-app/themes a real directory",
        path=f"{herdr_app_dir}/themes",
    )
    for entry in ("settings.json", "themes/tokyo-night.json"):
        if host.name == "@local":
            target = str(DEPLOY_DIR / "herdr-app" / entry)
        else:
            target = f"{link_base}/herdr-app/{entry}"
            files.put(
                name=f"Copy Herdr app {entry}",
                src=str(DEPLOY_DIR / "herdr-app" / entry),
                dest=target,
            )
        files.link(
            name=f"Link Herdr app {entry} into the repo",
            path=f"{herdr_app_dir}/{entry}",
            target=target,
            force=True,  # anything real there is moved to <path>.<timestamp>
        )

# The retired ghostty-config repo linked Ghostty's macOS config path into
# itself. Ghostty reads that file after ~/.config/ghostty and lets it win, and
# once the old checkout is deleted the link dangles. A real file there is the
# user's own, so it is only reported.
if darwin:
    old_ghostty = f"{home}/Library/Application Support/com.mitchellh.ghostty/config"
    old_link = host.get_fact(Link, path=old_ghostty)
    if old_link and "ghostty-config" in old_link["link_target"]:
        files.link(name="Remove the old ghostty-config link", path=old_ghostty, present=False)
    elif old_link is False:
        logger.warning(f"{old_ghostty} overrides ~/.config/ghostty/config")

# --- tools -------------------------------------------------------------------

if darwin:
    brew.packages(
        name="Install the tools from Homebrew",
        packages=sorted({formula for formula, _ in TOOLS.values() if formula}),
        _env=brew_env,
        _ignore_errors=True,  # one unavailable formula must not stop the rest
    )
    brew.casks(
        name="Install the apps and fonts from Homebrew",
        casks=CASKS,
        _env=brew_env,
        _ignore_errors=True,
    )
else:
    # Work out what is missing from a fact gathered without sudo, and declare the
    # operation only when there is something to install. Every fact apt.packages
    # gathers for itself inherits its _sudo — the dpkg list, and the update stamp
    # that cache_time reads — so declaring it unconditionally asks for a sudo
    # password on every run, including a --dry with nothing to do. Same reasoning
    # as the /etc/shells gate below.
    installed = host.get_fact(DebPackages)
    missing = sorted(
        {package for _, package in TOOLS.values() if package and package not in installed}
    )
    if missing:
        # Deliberately no _ignore_errors: apt is transactional, so a failure means
        # TOOLS names a package this distribution does not have, and the run
        # should stop and say so rather than carry on half-installed.
        apt.packages(
            name="Install the tools from apt",
            packages=missing,
            update=True,
            cache_time=3600,
            _sudo=sudo,
        )

    # raspi-utils-core exists only on Raspberry Pi OS; asking apt for it anywhere
    # else fails the whole transaction. Replaces install.sh's apt-cache probe.
    model = "".join(host.get_fact(FileContents, path="/proc/device-tree/model") or [])
    if "Raspberry Pi" in model and "raspi-utils-core" not in installed:
        apt.packages(
            name="Install vcgencmd for cpu --temp",
            packages=["raspi-utils-core"],
            _sudo=sudo,
        )

    # The release installs compare the installed version with the constant, so
    # bumping the constant is the whole update. Each binary is written to .new and
    # renamed over the old one: writing into a running binary fails with "Text
    # file busy", and a download cut off midway never reaches the real path.
    bandwhich = "/usr/local/bin/bandwhich"
    if host.get_fact(Command, command=f"{bandwhich} --version 2>/dev/null || true") != (
        f"bandwhich {BANDWHICH}"
    ):
        server.shell(
            name=f"Install bandwhich {BANDWHICH} from its release archive",
            commands=[
                f"curl -fsSL {BANDWHICH_URL.format(arch=host.get_fact(Arch))}"
                f" | tar -xzO bandwhich > {bandwhich}.new"
                f" && chmod 755 {bandwhich}.new && mv {bandwhich}.new {bandwhich}"
                f" || {{ rm -f {bandwhich}.new; exit 1; }}"
            ],
            _sudo=sudo,
            _ignore_errors=True,  # a download failure is not a reason to stop
        )

    herdr = "/usr/local/bin/herdr"
    if host.get_fact(Command, command=f"{herdr} --version 2>/dev/null || true") != (
        f"herdr {HERDR}"
    ):
        server.shell(
            name=f"Install herdr {HERDR} from its release binary",
            commands=[
                f"curl -fsSL -o {herdr}.new {HERDR_URL.format(arch=host.get_fact(Arch))}"
                f" && chmod 755 {herdr}.new && mv {herdr}.new {herdr}"
                f" || {{ rm -f {herdr}.new; exit 1; }}"
            ],
            _sudo=sudo,
            _ignore_errors=True,  # a download failure is not a reason to stop
        )

    # Per user, so no sudo: fontconfig searches $XDG_DATA_HOME/fonts. The font has
    # no version command, so the install leaves a VERSION file to compare. A new
    # release is unpacked beside the old one and swapped in whole, so files it
    # dropped do not linger and a failed download leaves the old font working.
    font_dir = f"{data_home}/fonts/0xProto"
    if host.get_fact(Command, command=f"cat '{font_dir}/VERSION' 2>/dev/null || true") != (
        NERD_FONTS
    ):
        server.shell(
            name=f"Install 0xProto Nerd Font {NERD_FONTS} from its release archive",
            commands=[
                f"rm -rf '{font_dir}.new' && mkdir -p '{font_dir}.new'",
                f"curl -fsSL {PROTO_FONT_URL} | tar -xJ --no-same-owner -C '{font_dir}.new'"
                f" || {{ rm -rf '{font_dir}.new'; exit 1; }}",
                f"echo {NERD_FONTS} > '{font_dir}.new/VERSION'",
                f"rm -rf '{font_dir}' && mv '{font_dir}.new' '{font_dir}'",
                f"fc-cache '{font_dir}'",
            ],
            _ignore_errors=True,  # without it foot falls back to its default font
        )

for tool, url in MANUAL.items():
    if not host.get_fact(Which, command=tool):
        logger.warning(f"{tool} is not installed and needs a manual install: {url}")

# --- Claude Code ---------------------------------------------------------------

# The herdr-tab-label plugin comes from this repo's own marketplace in claude/,
# and herdr's Claude integration is installed alongside it. Both installers edit
# ~/.claude/settings.json themselves; deploy.py never touches that file, because
# Claude rewrites it. Each step is gated on its listing so a second run declares
# nothing. ADR 0003 has the reasoning.
claude_bin = host.get_fact(Which, command="claude")
if claude_bin:
    if host.name == "@local":
        marketplace_dir = str(DEPLOY_DIR / "claude")
    else:
        marketplace_dir = f"{link_base}/claude"
        files.sync(
            name="Copy the Claude Code marketplace",
            src=str(DEPLOY_DIR / "claude"),
            dest=marketplace_dir,
            delete=True,
        )

    marketplaces = json.loads(
        host.get_fact(Command, command=f"{claude_bin} plugin marketplace list --json")
    )
    if "terminal-config" not in (m["name"] for m in marketplaces):
        server.shell(
            name="Add this repo's Claude Code marketplace",
            commands=[f"{claude_bin} plugin marketplace add '{marketplace_dir}'"],
        )

    plugins = json.loads(host.get_fact(Command, command=f"{claude_bin} plugin list --json"))
    if not any(p["id"] == "herdr-tab-label@terminal-config" and p["enabled"] for p in plugins):
        server.shell(
            name="Install the herdr-tab-label Claude Code plugin",
            commands=[f"{claude_bin} plugin install herdr-tab-label@terminal-config"],
        )

    # herdr may be installed by this very run, so its absence is not a reason
    # to skip; on a machine where it never arrives the install fails visibly.
    # status says "claude: current (v11)" when up to date, and "not installed"
    # or "outdated" otherwise; install also updates an outdated one.
    herdr_bin = f"{brew_dir}/herdr" if darwin else "/usr/local/bin/herdr"
    integrations = host.get_fact(
        Command, command=f"{herdr_bin} integration status 2>/dev/null || true"
    )
    if not any(line.startswith("claude: current") for line in integrations.splitlines()):
        server.shell(
            name="Install herdr's Claude Code integration",
            commands=[f"{herdr_bin} integration install claude"],
            _ignore_errors=True,  # without it only herdr's agent status is missing
        )

# --- login shell -------------------------------------------------------------

# chsh only accepts shells listed here, and the file may not exist yet. Gate the
# write on a plain read: _sudo propagates into the FindInFile fact files.line
# gathers, so declaring it unconditionally asks for a sudo password on every run,
# including runs with nothing to do. /etc/shells is world-readable.
shells = host.get_fact(FileContents, path="/etc/shells") or []
if fish_path not in (line.strip() for line in shells):
    files.line(
        name="List fish in /etc/shells",
        path="/etc/shells",
        line=f"^{re.escape(fish_path)}$",
        replace=fish_path,
        _sudo=sudo,
    )

# getpwnam asks the system user database: /etc/passwd on Linux, Directory
# Services on macOS. perl's q() avoids $ARGV, so nothing needs shell quoting.
current_shell = host.get_fact(
    Command, command=f"perl -e 'print((getpwnam(q({user})))[8])'"
)
if current_shell != fish_path:
    server.shell(
        name="Make fish the login shell",
        commands=[f"chsh -s {fish_path} {user}"],
        _sudo=sudo,
        _ignore_errors=True,
    )
