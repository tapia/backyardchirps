# Installation

From a blank SD card to a live site. Flash the card, run one command, and wait for the
downloads.

## What you need

- Raspberry Pi 4 or 5, microSD card 32 GB or larger
- A USB microphone or audio interface
- Raspberry Pi OS, 64-bit, Debian 13 (trixie) or newer

Nothing else is supported. The installer checks the board, the architecture, the operating system
and that something can record before it writes anything, and stops with a clear message when one
of them is wrong.

## 1. Flash the OS

Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) with **Raspberry Pi OS
(64-bit)**. It has to be the trixie release or newer, because the station runs on the `python3`
that Raspberry Pi OS installs and trixie is where that became 3.13. A Pi still on bookworm needs
upgrading first, or reflashing, which is the easier of the two.

Click **Edit Settings** before writing and set the hostname, username, password, and WiFi
network, then enable SSH under **Services**. Write the image, boot the Pi, plug in the
microphone, wait a minute, and connect:

```bash
ssh <your-username>@raspberrypi.local
```

## 2. Run the installer

```bash
curl -fsSL https://raw.githubusercontent.com/tapia/backyardchirps/main/install.sh | sudo bash
```

It checks the machine, tells apt where the project's packages come from, and installs them.
Everything after that is apt's work: the files, the service user, the data directory, the
database and the site all come from the packages. The BirdNET acoustic model is fetched in the
background afterwards, and is what takes the longest.

If this Pi already has a station on it from an older version of this project, the packages take
it over. Every recording survives that, and you do not have to do anything first.

When it finishes it prints the address of your station and a setup token:

```
 Your station is installed. Open it and finish setting it up:

   http://raspberrypi.local

 Setup token: 4f3a...
```

Keep the token. The wizard asks for it, and it is the only way to create the first admin
account.

The station is not recording yet. A station that does not know where it is would match every
call against every species on earth, so the recorder waits until you have told it.

## 3. Finish setting it up

Open that address from any machine on the same network. The site takes you straight to the
wizard, which asks for the token and then walks through six short steps:

| Step | What it wants |
|---|---|
| Language | English or Spanish, changeable later |
| Your account | The token, plus the username and password you will log in with |
| Where the station is | Click the map, type the coordinates, or use the **Use my location** button |
| Region pack | The range maps and seasonality charts for your part of the world. Pick one from the list, and it downloads while you finish the rest |
| Microphone | Which input to record from, with a level meter to check it hears you |
| Ready | Finishing starts the recorder |

Only the account and the location really matter. Everything else has a working default and
is on the settings page afterwards, including the confidence thresholds and the Telegram
notifications.

The region pack is hundreds of megabytes and takes a few minutes on a Pi, so nothing waits for
it. The last step says how far it has got, and pressing Finish does not stop it.

Finishing deletes the token, so the wizard cannot be opened a second time. From then on you
get in with the account you made.

## What it installed

Three packages, which apt installs together:

| Package | Holds |
|---|---|
| `backyardchirps` | The code, the website, and every file that says how the station is wired |
| `backyardchirps-deps` | The Python environment, built ready so nothing is compiled on your Pi |
| `backyardchirps-species-data` | The taxonomy and the species photos |

```
/usr/lib/backyardchirps/     the code
/opt/backyardchirps/venv/    the Python environment
/usr/share/backyardchirps/   the website and the species data

/var/lib/backyardchirps/
├── .env  detections.db  setup-token
├── clips/     the recordings
├── models/    BirdNET acoustic model and GeoModel
└── species/   per-station species data
```

Code and data are kept apart on purpose. An update replaces the first and never touches the
second, so your recordings survive every version.

Two services and four timers run as a dedicated `backyardchirps` user, which has no password
and no login shell:

| Unit | Does |
|---|---|
| `backyardchirps-web` | The website and the API |
| `backyardchirps-recorder` | Audio capture and identification, always running |
| `backyardchirps-update-species.timer` | Rebuilds the station's species list |
| `backyardchirps-clip-disk-quota.timer` | Deletes old recordings when the disk fills |
| `backyardchirps-check-update.timer` | Asks once a day whether a newer version exists |
| `backyardchirps-update-region-pack.timer` | Updates the region pack once a day, when a new build is published |

Check them at any time:

```bash
sudo systemctl status backyardchirps-web backyardchirps-recorder
```

## Reaching the station by name

The installer sets the site up for `http://<hostname>.local` plus the address the Pi had when it
ran. The `.local` name keeps working if the address changes, but only from machines that speak
mDNS.

The raw address is the fragile part: your router can hand the Pi a different one after a reboot,
and the site then refuses the request. Set a DHCP reservation for the Pi in your router, which
fixes it permanently.

The station serves plain HTTP on your own network. Putting it on the public internet is not
covered here, and is not something the project supports today.

## Updating

The station checks once a day and puts a badge beside its version when a newer one exists.
Press the button next to that badge and it installs it: it backs the database up first, then
replaces the code, migrates and restarts. Your `.env`, database, account and recordings are
left alone. If the site does not come back afterwards, the station puts the previous version
back on its own rather than leaving you with a machine you can only reach over ssh.

There is nothing to re-run here, and you never need this page again after the first install.

By hand, if you would rather:

```bash
sudo apt-get update && sudo apt-get install --only-upgrade backyardchirps
```

## Uninstalling

```bash
sudo apt-get remove backyardchirps
```

That takes the software away and keeps every recording, so installing again later picks up
where you left off.

```bash
sudo apt-get purge backyardchirps backyardchirps-deps backyardchirps-species-data
```

That deletes the data directory as well: the database, the recordings, everything. It does not
ask, because Debian gives a purge no way to keep anything, so be sure before you run it. It
prints how many recordings it is about to delete just before it does.

Either way nginx and the other system packages stay: they were useful before this and something
else may be using them.

## When something goes wrong

Everything the installer printed is also in `/var/log/backyardchirps-install.log`, including the
output of the step that failed.

| Symptom | Look at |
|---|---|
| The installer stopped early | The last lines of the log. Every failure names what it wanted |
| An update left the package half installed | `sudo dpkg --configure -a`, which finishes what apt started |
| The site does not answer | `sudo systemctl status backyardchirps-web nginx` |
| No detections appear | `sudo journalctl -u backyardchirps-recorder -n 50`, usually the microphone |
| The browser says the host is not allowed | The address changed. See "Reaching the station by name" |

The [admin guide](admin-guide.md) covers running the station day to day.

## Installing your own build

The path above installs a published release. If you are working on the code and want your own
build on a Pi, you build the packages and install those: see
[deployment.md](devel/deployment.md).
