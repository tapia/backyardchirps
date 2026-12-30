# Getting a build onto your own Pi

A station always runs from something built elsewhere, including yours. There is no checkout on a
Pi and no deploy from source, whichever path you take.

That means putting your own work on a Pi is the same two moves a stranger makes, in the same
order. Build something installable, then install it. There are two ways to do it:

| | What lands on the Pi | Who installs it | Triggered by |
|---|---|---|---|
| **Through the archive** | the signed packages, from the published apt repository | the station's own updater | pushing to `main`, then Update on the station |
| **Manual** | packages you built yourself | you, over ssh | you |

Both put the same files in the same places. The difference is only who built them and how they
got there, so a machine can move between the two freely.

What each package holds is in [releases.md](releases.md). Why they are split that way, and
why the key is one of them, is in [debian-packaging.md](debian-packaging.md).

Anyone running a station rather than developing one wants
[installation.md](../installation.md) instead.

## What you end up with

```
Your network → nginx :80
                 ├─ /          Vue SPA
                 ├─ /static/   Django admin assets
                 └─ /api /admin Gunicorn (Django)

Alongside: backyardchirps-recorder  audio capture + BirdNET, always running
```

Where each part of it lives:

| | |
|---|---|
| The code | `/usr/lib/backyardchirps`, one copy, replaced in place by every upgrade |
| The virtualenv | `/opt/backyardchirps/venv`, built in CI and shipped, never built on the Pi |
| The units | `/usr/lib/systemd/system`, so a drop-in under `/etc` is the way to override one |
| `.env`, database, clips, models | `/var/lib/backyardchirps`, which an upgrade never touches |

The full package layout is in [releases.md](releases.md).

## Setting a fresh Pi up

Run the installer, the same one a user runs. It checks the machine, tells apt where the packages
come from, and installs them; everything after that is the packages' own doing.

```bash
curl -fsSL https://raw.githubusercontent.com/tapia/backyardchirps/main/install.sh | sudo bash
```

For a machine you are developing on, add `--suite unstable` and it follows the per-commit
builds instead of the releases. It has to be passed to the installer rather than set
afterwards, because the choice is read once, when the keyring package is configured. Changing
it later takes an extra step, described in [debian-packaging.md](debian-packaging.md).

```bash
curl -fsSL https://raw.githubusercontent.com/tapia/backyardchirps/main/install.sh \
    | sudo bash -s -- --suite unstable
```

Then open the address it prints and finish the setup wizard, which creates the admin account and
the location. Until that is done the recorder stays stopped on purpose: a station with no
coordinates would match against every species on earth.

There is nothing else to do by hand. No clone, no Node, no `.env` to write, no heredoc to paste.

## The manual path

Build the packages on your development machine and install them on the Pi. `--no-project` keeps
the builder out of the project environment, which it needs nothing from.

**The build has to happen on arm64.** The virtualenv is resolved inside a `debian:trixie`
container for the architecture a Pi has, and on an amd64 machine the wheels resolve for the wrong
one.

```bash
uv run --no-project python tools/build_packages.py \
    --version-suffix "+main.$(git rev-list --count HEAD).$(git rev-parse --short=7 HEAD)" \
    --output-dir /tmp/packages
scp /tmp/packages/*.deb pi.local:/tmp/
ssh pi.local "sudo apt-get install -y --allow-downgrades /tmp/*.deb"
```

`--version-suffix` gives the build a version of its own, so the station can tell you which commit
is live. The commit count is what orders two of them; see [releases.md](releases.md).
`--allow-downgrades` is there because a build off one branch does not always sort above the one
already installed.

Installing again is how a station updates. It leaves `.env`, the database, the recordings and the
admin account alone.

## Through the archive

Push to `main`. Publish builds, signs and publishes a package for that commit into the
`unstable` suite, and the station installs it the way an owner's station installs a release:
its daily check notices, the badge appears on the status page, and Update does the rest.

Nothing triggered from GitHub runs on the Pi. There is no runner and no job holding a key to
a machine in somebody's home. The station pulls, on its own schedule, through the same path
every other station uses, which is the path worth exercising anyway.

To ask now rather than wait for the daily check:

```bash
sudo /usr/lib/backyardchirps/bin/check-update
```

Update installs whatever `unstable` offers at that moment, which is not necessarily the
commit you had in mind: push twice quickly and the station lands on the second one. If you
need a particular commit, use the manual path above and name the version.

Pressing Update is also what an owner does, so a failure here is a failure they would have
had. The station saves the `.deb` files of what is running before it installs anything, backs
the database up in the package's own `postinst`, and rolls back if the site does not answer
afterwards.

### The suite this Pi follows

The keyring package ships `/etc/apt/sources.list.d/backyardchirps.sources` naming `stable`,
which is releases only, and rewrites that one line from `/etc/backyardchirps/channel` every
time it is configured. A development station says `unstable` in that channel file, so it is
offered a build of every commit. The address and the key still come from the package, so a
move of the archive reaches it like any other station.
[debian-packaging.md](debian-packaging.md) has the why, and the one command that applies a
change to the channel.

A fresh machine gets there in one step, because the installer writes the channel before the
keyring package is unpacked:

```bash
curl -fsSL https://raw.githubusercontent.com/tapia/backyardchirps/main/install.sh \
    | sudo bash -s -- --suite unstable
```

### It only ever refreshes our own source

Both the daily check and the update itself scope `apt-get update` to that one source file. A
Debian mirror that is down, or a source the owner added whose key has expired, must not make
a station report "update check failed" about something that has nothing to do with it.

The daily check also brings the keyring package up to date, which is how a change of archive
address or of signing key reaches a station whose owner never presses anything.

The sharp edge: the Pi's ordinary Debian lists are therefore never refreshed by an update.
Nothing notices while the package's `Depends` stay as they are, since everything they name is
already installed. Add a new one and the install fails with a package apt cannot find, and
the fix is a plain `sudo apt-get update` on the Pi.

## What an update does

Every decision the old installer made is in the maintainer scripts instead. For reading an
update log: `preinst` stops the two daemons; `postinst` backs the database up, runs the migrations,
writes `.env` if it is missing, validates the sudoers policy, enables the units and reloads
nginx. The model download is a unit that starts in the background rather than a step in the
transaction, so a Zenodo outage cannot leave the package unconfigured.

The one thing that is genuinely worse than the old path: there is no atomic swap. The old
installer moved a symlink last, so a failure anywhere above it left a station still working. dpkg
unpacks in place, so a failure between unpack and the end of `postinst` leaves new code against a
database the migrations may not have reached, with the services down. The recovery is
`sudo dpkg --configure -a`. This was accepted deliberately, in exchange for the health check and
the automatic rollback. Why that was the right way round is under "What got worse" in
[debian-packaging.md](debian-packaging.md).

## Trusting the archive

Once per machine, by hand. apt will not fetch a signed package until it holds the key, and the
key is inside a package, so the way in is to download that one package over HTTPS and hand it
straight to dpkg. It is the only thing a station ever trusts on the strength of TLS alone.

The one-line installer does this for you. These steps are for a machine you are wiring up by
hand, or one taken over from an older station, which never runs the installer.

```bash
# Read the version out of the repository rather than guessing it: the keyring package is
# versioned by commit count over packaging/apt.
BASE=https://apt.example.com
KEYRING="$(curl -fsSL "$BASE/dists/stable/main/binary-arm64/Packages" \
  | awk '/^Filename:.*archive-keyring/ {print $2}')"
curl -fsSLO "$BASE/$KEYRING"
sudo dpkg -i "$(basename "$KEYRING")"
```

Then say which suite the machine follows, and apply it. The keyring package reads the channel
when it is configured, so a channel written after it was installed needs the reinstall:

```bash
echo unstable | sudo tee /etc/backyardchirps/channel
sudo apt-get install -y --reinstall backyardchirps-archive-keyring
grep '^Suites:' /etc/apt/sources.list.d/backyardchirps.sources
```

## Moving an older station onto packages

For a Pi set up before any of this: running from a checkout in `~/backyardchirps`, or from a
release tarball under `/opt/backyardchirps`, with the units pointing into one of them. It happens
once and it keeps every recording, because the data directory is already separate and never
moves.

The packages did carry a step that did this automatically. It was deleted once every station had
moved across, and it is written up in [debian-packaging.md](debian-packaging.md).

```bash
# 1. Stop the station.
sudo systemctl stop backyardchirps-web backyardchirps-recorder

# 2. Remove the units pointing into the checkout, so the packaged ones are not shadowed.
#    systemd searches /etc before /usr, so anything left here wins for ever.
sudo rm -f /etc/systemd/system/backyardchirps-*
sudo systemctl daemon-reload

# 3. Install the packages over the top. They leave .env and the database where they are.
curl -fsSL https://raw.githubusercontent.com/tapia/backyardchirps/main/install.sh | sudo bash

# 4. Check it came up, then remove what the old layout needed.
systemctl is-active backyardchirps-web
rm -rf ~/backyardchirps
sudo rm -f /etc/sudoers.d/backyardchirps-checkout
sudo apt-get purge nodejs
```

The database is the same file throughout and no migration is reversed, so going back is
restoring the old units and pointing them at whatever they used to run.

For a station that came from a release tarball, add one thing to step 4: `/opt/backyardchirps`
holds its old releases, and once the packaged station is answering they are only taking up space.
Leave `/opt/backyardchirps/venv` alone, though. That directory belongs to the packages now.

## Leftovers from the rename

The project was called `birds-recorder` before it was called `backyardchirps`. A station set up
before that rename still carries root-owned files under the old name.

Nothing removes them for you. A fresh machine never has them, which is why no test finds them
either, so this is for reading when a station does something a clean install cannot account for.

Two have turned up so far:

| File | What it does if you leave it |
|---|---|
| `/etc/nginx/sites-enabled/birds-recorder` | It names a `server_name`, and an exact match beats the default server, so it takes every request and serves whatever document root it points at. Where the old checkout is gone, that is a 500 on every page. The project's own block now says `listen 80 default_server`, so a second claim fails at `nginx -t` rather than quietly winning |
| `/etc/sudoers.d/birds-recorder` | It grants the deploying account rights over `birds-web`, `birds-recorder` and `birds-update-species`, none of which exist any more. Nothing extra where that account already has full sudo, and a wider grant than anyone intended where it does not |

To find whatever else is still there:

```bash
sudo grep -rl 'birds-recorder\|birds-web\|birds-update' /etc 2> /dev/null
ls -d /opt/birds* /var/lib/birds* /etc/systemd/system/birds* 2> /dev/null
```

Read each file before deleting it, and run `sudo visudo -c` after removing anything from
`sudoers.d`. When the live station does something a clean install cannot account for, a file under
the old name is worth ruling out before the code is.

## Testing the preflight checks

```bash
uv run pytest tests/unit/test_preflight.py
```

Fast, no container, and it runs anywhere, so it is part of the ordinary test suite.
`install.sh` reads the machine through five overridable values (`DEVICE_TREE_MODEL_FILE`,
`OS_RELEASE_FILE`, `ASOUND_PCM_FILE`, `RPI_ISSUE_FILE`, `SYSTEM_ARCHITECTURE`), so the test
writes fixture files to a temporary directory, points those values at them, and asserts both
that a good machine is accepted and that a bad one is refused **for the right reason**.

This exists because preflight is the one part of `install.sh` the container test cannot reach: a
container is not a Pi, so the container test passes `--ignore-preflight`. Three of the four checks
shipped broken as a result and were only found by deploying to real hardware. `--preflight-only`
runs the checks and stops, installing nothing and needing no root.

If you add a check, add a case for it here. Anything in that block is otherwise untested until it
reaches somebody's Pi.

## Testing an install without a Pi

`tools/container/` boots a clean Debian trixie machine under systemd, builds the packages, and
installs them with apt. It is where the maintainer scripts get debugged, since `preinst`,
`postinst`, `prerm` and `postrm` hold every decision the old installer used to make.

```bash
uv run --no-project --with pytest pytest tools/container -v -s
uv run --no-project --with pytest pytest tools/container -v -s --keep-station
```

It is pytest, but it is not part of the project suite: `tools/container` is outside `testpaths`,
so `uv run pytest` never picks it up and a slow run stays something you ask for. `--no-project`
keeps it out of the project environment, which none of it needs, and `-s` is what lets the
fixtures report progress while they work.

`tools/container/pytest.ini` is why nothing else has to be passed. pytest reads one configuration
file, the nearest one above the paths it was given, so that file is the whole configuration of a
container run: no coverage report to overwrite `coverage.xml` with, and no
`DJANGO_SETTINGS_MODULE`, which would otherwise wake pytest-django up and have it import settings
that read `SECRET_KEY` from an environment CI does not set.

The image is `debian:trixie`, matching what Raspberry Pi OS is built on. That is not a detail: the
Debian release decides which Python the virtualenv is built against, and the package says so with
`Depends: python3.13`.

Docker runs the station, and it needs a privileged container with a private cgroup namespace to
boot an init process. Those flags are in `RUN_FLAGS` in `station.py`, with a comment on the one
thing not to add back.

`.github/workflows/packages.yml` runs this on every change to `packaging/`, the package builders
or the locked dependencies, on a runner that has the gettext a package build needs. When it fails
it prints the tail of the station's install log into the job output, so the reason is visible
without opening a container that no longer exists.

The packages go into `/srv/apt` inside the machine and are read through a `file:` source, so
nothing is served over HTTP and nothing is signed. What that skips is the transport, which is the
part this project does not write; the download, the dependency resolution and the unpack are
apt's real ones.

One machine, walked through seven states: installed, given an owner, upgraded by hand, updated by
the station itself, rolled back out of that update, removed, purged. **The tests are written in
that order and depend on it.** The last two take the station apart, so an assertion about a
working one belongs above them.

Building the packages is the slow part, minutes on a cold cache, and the fixtures do it by
default. `--packages-dir DIR` installs .deb files that are already built, which is what a second
run wants and what `packages.yml` passes so that CI builds them once. Pass `-c
tools/container/pytest.ini` along with it: the option is unknown until `conftest.py` loads, so
pytest reads `DIR` as another test path and picks up `pyproject.toml` instead of the suite's own
configuration.

```bash
uv run --no-project --with pytest pytest -c tools/container/pytest.ini \
    tools/container/test_container_apt.py -v -s --packages-dir build/packages
```

Three things this chain proves that no unit test can. A station compiles nothing: there is no
`uv` and no compiler on the machine, and the virtualenv arrives built. `apt remove` leaves the
recordings while `apt purge` takes them, which is the distinction an owner is promised. And the
station can update and roll itself back, which is the pair of scripts that run as root and
replace the code underneath the process running them.

## Where else to look

| | |
|---|---|
| [installation.md](../installation.md) | Installing a release, the path a user takes |
| [architecture.md](architecture.md) | Runtime shape, backend layout, local setup |
| [releases.md](releases.md) | Cutting a version and what ships in one |
| [debian-packaging.md](debian-packaging.md) | Why the packaging is shaped the way it is, and what is left to do |
