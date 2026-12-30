# Releases

## Cutting one

Versions are semver, and a release is published by hand:

```bash
# 1. Bump `version` in pyproject.toml and push it to main.
# 2. Run the Publish workflow by hand, leaving version_suffix empty.
# 3. Tag the commit it built, so the version has a commit to point at.
git tag v0.3.0 && git push origin v0.3.0
```

The empty suffix is the whole difference. A push to main publishes a local version, which only
the per-commit suite offers; a run with no suffix publishes the version in `pyproject.toml`
itself, and that goes to both suites. So the released channel only ever changes when somebody
asks for it.

Running it by hand rather than on the tag is deliberate for now. A release is the one publish
that reaches stations an owner runs, and it is worth being a decision somebody makes rather than
a side effect of pushing a tag. Wiring the tag up later is a small change to `publish.yml`.

CI is not a gate on Publish, so check it is green on the commit you are about to release. The
deploy workflow does gate on it, which is what keeps a failing commit off the test Pi, but
nothing stops Publish building one.

## What gets published

The packages, into the apt repository. See "The Debian packages" below for what each one holds
and "The apt repository" for how they are laid out and signed.

A GitHub release is no longer part of this, and neither is a tarball. What an owner installs is
three `.deb` files from the project's own apt repository, and nothing else is published.

## Why what ships is an allowlist

Every packaging step names the files that go in rather than the ones to leave out. A published
version is public and permanent, and a list of exclusions fails in a particular way: a file added
to the repository later ships without anyone noticing. A working copy holding a real `.env` is
exactly that case, and that file has the secret key and every API token in it.

Two things give that property for free. The wheel is built from
`[tool.hatch.build.targets.wheel]`, so what counts as code is decided in one place. And every
`contents:` entry in an nfpm manifest points at a path inside a staging tree the builder laid
out, so a file ships only because the builder put it there on purpose.

## The prebuilt frontend

The build compiles `frontend/dist` and the app package carries the result, so a station needs no
Node, no `npm ci` and none of the minutes those take on a Pi.

`frontend/src` is not in the package. What ships is the built output, and the source stays one
`git clone` away for anyone who wants it, as the AGPL requires.

## The Python version

A station never chooses an interpreter. The virtualenv is built in a `debian:trixie` container
against the Python that Debian release ships, and the deps package says so with
`Depends: python3.13`, so apt refuses to install it anywhere that interpreter is missing.

That is stricter than the old arrangement, where a station built against whatever apt had. It is
also the thing to remember when Raspberry Pi OS moves to Debian 14: the virtualenv has to be
rebuilt, and every station moves at once.

`.python-version` stays in the repository, where it pins development and CI to one interpreter.

## Version reporting

`settings.VERSION` is read from the `pyproject.toml` metadata at import and shown on the server
status page. Because the project installs itself (`[build-system]` with hatchling), that metadata
is written when `uv sync` runs, so **a new version number only takes effect after a sync**. Every
deploy runs `uv sync`, so production is always correct. A development machine needs one `uv sync`
after changing the number.

## Builds that are not releases

A station can track `unstable`, which means installing a build per commit rather than per tag.
`--version-suffix` is what tells those apart:

```bash
uv run --no-project python tools/build_packages.py --version-suffix "+main.101.a1b2c3d" --output-dir .
```

The suffix reaches the package version and the version inside the dist-info, which is what the
status page ends up showing. `--print-main-version` composes the whole string the way a push
does, and both workflows read it from there rather than building it themselves.

Only the staged copy is rewritten. The `pyproject.toml` in the repository is never written to.

The suffix has to be a PEP 440 local version, a `+` followed by letters, digits and dots, and the
script refuses anything else. That is also what keeps it from being a way to mistag a release: no
local version can equal the version a release is cut at, and a release run passes no suffix at
all.

Worth knowing for the updater: `0.1.0+main.a1b2c3d` sorts **above** `0.1.0` under PEP 440. A
station tracking `unstable` is therefore ahead of the newest stable release by that comparison, which
is true but not what a plain "is there something newer" check should conclude.

## The Debian packages

What a station installs, built on every pull request and published to the project's own
repository. How they came to replace a tarball and a thousand lines of installer is
[debian-packaging.md](debian-packaging.md).

```bash
uv run --no-project python tools/build_packages.py                      # the three a station installs
uv run --no-project python tools/build_packages.py --only backyardchirps
```

Three packages a station installs, split by how often each changes:

| Package | Holds | Rebuilt when | Size |
|---|---|---|---|
| `backyardchirps` | the code, the built frontend, the collected static files, the units, the nginx site, the sudoers policy | every release | a couple of MB |
| `backyardchirps-deps` | the virtualenv | `uv.lock` changes | a few hundred MB |
| `backyardchirps-species-data` | the taxonomy and the species photos | the taxonomy changes | tens of MB |

A fourth, `backyardchirps-archive-keyring`, holds the key a station verifies packages against and
the apt source naming it. A plain run does not build it, since it needs the archive key that only
the publish job has:

```bash
uv run --no-project python tools/build_packages.py --only backyardchirps-archive-keyring \
    --apt-key KEY.gpg --apt-base-url https://apt.example.com
```

The split is what makes an ordinary release small. Everything that dominates the size of a
station, the virtualenv and the species data, changes on somebody else's schedule rather than on
ours, so a release that only changes the code is a download of a couple of MB.

**The virtualenv is built in a container**, from `packaging/Dockerfile`, on `debian:trixie` and at
`/opt/backyardchirps/venv`, the path it installs to. Build path and install path being the same
means no shebang is rewritten afterwards and the bytecode compiled there is bytecode a station
uses. It has to be built on arm64: the wheels are native code, and the import check at the end of
that Dockerfile is what catches a build on the wrong machine. `collectstatic` runs in the same
container, so the admin assets come from exactly the Django a station will run.

**The wheel is the manifest.** `tools/build_packages.py` runs `uv build --wheel` and unpacks the
result into `/usr/lib/backyardchirps`, so `[tool.hatch.build.targets.wheel]` in `pyproject.toml`
decides what counts as code, and there is no second allowlist to keep in step with it. Beside the
code goes an unversioned `backyardchirps.dist-info/METADATA`, which is where `settings.VERSION`
is read from, and the venv gets a one-line `.pth` file naming the code directory.

`packaging/nfpm/*.yaml` names what goes in each package. Every `src` in them is inside a staging
tree the builder lays out, so a file ships only when the build put it there on purpose. The rest
of `packaging/` is the files a station gets as they are: the units, the nginx site,
`/etc/default/backyardchirps`, the sudoers policy and the four maintainer scripts.

`tests/unit/packaging/` holds those files to each other without building anything, and
`.github/workflows/packages.yml` builds the real thing, runs `lintian` over it, and installs it on
a clean machine.

## The apt repository

`tools/build_repository.py` turns a pool of `.deb` files into the signed tree stations read.
There is no database: it reads the packages it is given, decides which to keep, lays them out and
regenerates every index, so pruning is deleting a file and the whole tree copies to any host that
serves HTTPS.

```bash
uv run --no-project python tools/build_repository.py --pool build/pool --add build/packages/*.deb
```

Two suites share one pool. `stable` is releases only, and is what a station follows. `unstable`
also carries the build made on every push, which is how the deploy Pi runs real hardware against
every commit. A version with a PEP 440 local part goes to `unstable` alone, and that is the whole
mechanism keeping a contributor's commit away from a station. The `main` in `+main.` names the
branch, not the suite.

One thing it refuses. The keyring package's version counts commits over `packaging/apt`, but
its key comes from a secret and its host from `vars.APT_BASE_URL`, so it is the only package
that can change while its version does not. A rebuild whose key or source file differs from the
published copy at the same version fails the build, because publishing it would leave every
station reading a dead host or trusting only the retired key, with nothing to see from either
end. Give it a version of its own with `--keyring-version`, or change a file in `packaging/apt`
in the same commit.

`.github/workflows/publish.yml` builds, signs and deploys. `.github/workflows/taxonomy.yml` runs
nightly, downloads the taxonomy, runs the suite against it, and calls the publish job only when
the download differs from the digest the published package carries.

Where the repository is hosted, and what moving it would cost, is in
[debian-packaging.md](debian-packaging.md).

`lintian` is advisory here and the job never fails on it, because a few of its rules are about
being in the Debian archive rather than about being a correct package. Four findings are expected
and deliberate:

| Finding | Why |
|---|---|
| `dir-or-file-in-opt` | The virtualenv lives in `/opt`, which is exactly what that directory is for: software that does not come from the distribution |
| `file-in-etc-not-marked-as-conffile` | The sudoers policy, on purpose. A privilege grant dpkg refuses to overwrite is a stale privilege grant |
| `package-installs-python-pycache-dir` | The bytecode is compiled into the package, so a station writes none of its own and `apt remove` takes the code directory with it |
| `no-changelog` | A Debian changelog would duplicate the release notes on GitHub, which is where `Changelog-Url` points |

Anything else it reports about the virtualenv package is upstream's: unstripped wheels, vendored
libraries and the like. What is worth reading is a new finding against `backyardchirps` itself.

## Region packs

The data that only makes sense for one part of the world does not ship in a release. It comes in
a **region pack**: a box, not a country, holding eBird occurrence rasters cropped to it and a
range map per species framed on it. A station resolves its coordinates against a packs index and
downloads the one covering it.

Packs and the code that builds them live in their own repository,
[tapia/backyardchirps-regional-packs](https://github.com/tapia/backyardchirps-regional-packs).
Two reasons they are not here. Drawing a range map needs contextily, geopandas and shapely, and a
station would install that stack on a Pi and never open it. And a release is tagged in semver
while a pack is dated and gets rebuilt whenever eBird publishes a new data year, so tying the two
together would force a station tag every time a pack changes.

That repository depends on this one and imports it, never the other way round. The call deciding
which species are plausible somewhere, `plausible_species_names_over`, is shared rather than
copied, so a pack cannot end up missing a raster that the station at its centre goes looking for.

## How many versions a station keeps

One. dpkg replaces the code in place, so there is no second copy on disk and nothing to prune.

What makes going back possible instead is the updater saving the packages of the version it is
about to replace, before it replaces it. That costs a few MB where keeping three whole releases
cost a few hundred, and it works with the network down, which is the one moment a station may
well not have it. The repository keeps a handful of older versions as well, but nothing depends
on that: a station never has to reach it to roll back.
