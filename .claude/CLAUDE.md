# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`pyinfra-node` is a [pyinfra](https://pyinfra.com) extension package: it exposes
`install()` / `uninstall()` deploy functions that another pyinfra project imports to install
Node.js on a host from the official nodejs.org release tarballs (not the NodeSource apt repo),
instead of copy-pasting task files. It follows pyinfra's
`pyinfra_*` extension convention — deploy functions wrapped in `@deploy(...)` from `pyinfra.api`,
taking explicit keyword arguments rather than reading `host.data`, so the caller's inventory model
stays decoupled from this library.

## Commands

Managed with `uv`; a `poethepoet` task runner wraps the common commands (`pyproject.toml`
`[tool.poe.tasks]`):

- `uv sync` — install/update the dev environment
- `uv run poe lint` — lint (`ruff check src`) then type check (`ty check src scripts tests`)
- `uv run poe fmt` — fix import order + format (`ruff check --select I --fix` then `ruff format`)
- `uv run poe test` (or `uv run pytest tests`) — run the test suite
- `uv run pytest tests/e2e/test_tasks.py::test_install_then_uninstall -v` — run the single e2e test
- `uv run poe env:configure` — install pre-commit hooks (ruff-check, ruff-format, LF line endings,
  gitlint) for local development
- `uv run poe project:upgrade` — bump `DEFAULT_VERSION` (in `tasks.py` and the README) to the
  latest Node.js LTS release (first `lts` entry of `https://nodejs.org/dist/index.json`), via
  `scripts/project.py`
- `uv run poe release:pre` / `release` / `release:post` — release steps (see "CI and release"),
  meant to run from the release workflows, not locally

Always invoke tools through `uv run <tool>` (or the `poe` tasks above). Do not call
`.venv/bin/<tool>` directly — `uv run` is what keeps the environment synced with `pyproject.toml`/
`uv.lock` before running, so a stale `.venv` doesn't silently mask dependency changes.

## Architecture

Source lives under `src/pyinfra_node/` (src layout, `uv_build` backend):

- **`tasks.py`** — the two public deploy functions, `install()` and `uninstall()`. `install()` is
  idempotent and does everything in one call: installs `DEFAULT_PREREQUISITES` with `apt`, then
  (only when needed — see below) downloads, verifies and installs the release, then links `node`,
  `npm`, `npx` into `/usr/local/bin` (always, so a deleted link is repaired). `uninstall()` removes
  the links, `/opt/nodejs` and the download cache, but deliberately leaves the apt prerequisites
  (shared system packages); it also clears `/opt/nodejs.new` and `/opt/nodejs.old` in case a run
  was interrupted mid-swap.
- **The release install** is three operations: `files.download` of the archive into `CACHE_DIR`
  (`/var/cache/pyinfra-node`), then a `server.shell` that unpacks it into `/opt/nodejs.new`, swaps
  it in with `mv` (a failed upgrade keeps the previous install) and deletes the archive. Two things
  make the download safe; keep both:
  - `sha256sum=` comes from `_release_sha256()`, which fetches `SHASUMS256.txt` **on the machine
    running pyinfra** (cached per version) while the operations are built. Without a checksum,
    `files.download` skips any file already at `dest`, so a failed run's truncated archive would
    break every later run; with it, a mismatching file is downloaded again and the download is
    verified.
  - `temp_dir=CACHE_DIR`: by default `files.download` writes curl's output to a predictable
    `/tmp/pyinfra-<sha1>` path that another local user could plant. Needs `pyinfra>=3.4`.
  Removing the archive is part of the shell step, not a `files.file(present=False)`: pyinfra reads
  facts when it builds operations, before the download runs, so that operation would see no file
  and do nothing.
- **`DEFAULT_PREREQUISITES`** covers both halves of the job: `ca-certificates`, `curl`, `tar`,
  `xz-utils` to fetch/verify/unpack, and `libatomic1` + `libstdc++6`, which the official binaries
  link dynamically. `libatomic1` is missing on `debian:12-slim` and `node` then fails with
  `libatomic.so.1: cannot open shared object file` — the e2e test exists to catch exactly this kind
  of gap, so don't drop packages from the list without running it.
- The release arch comes from pyinfra's `Arch` fact (`uname -m`) mapped through `_ARCHES`
  (`x86_64`/`amd64` → `x64`, `aarch64`/`arm64` → `arm64`); anything else raises `ValueError`.
- **`facts.py`** — `NodeVersion`, a pyinfra `FactBase` that runs `/opt/nodejs/bin/node --version`
  and strips the `v`, gated by `requires_command` so it returns `None` cleanly when Node.js isn't
  installed. The command ends in `|| true`: a `node` that exists but can't run (missing shared
  library, broken release) must read as `None` so `install()` reinstalls it, rather than failing
  the fact and the whole deploy. Also owns `INSTALL_DIR` / `NODE_PATH`, the path constants shared with `tasks.py`
  (imported from there, not the other way — `facts.py` has no dependency on `tasks.py`, keep it
  that way to avoid a circular import). `install()` skips the whole download/verify/unpack block
  when the fact already matches the requested `version`.
- **`__init__.py`** — re-exports the public surface: `install`, `uninstall`, `NodeVersion`,
  `DEFAULT_VERSION` and `DEFAULT_PREREQUISITES`.

## Testing

`tests/e2e/` runs the deploy functions against a real container via pyinfra's native `@podman`
connector (not `@docker` — `pyinfra @podman/<container>` works because pyinfra ships a
`PodmanConnector`).

- `tests/fixtures/debian/Containerfile` is a bare `debian:12-slim` running `sleep infinity`, with
  no curl, CA certificates or xz on purpose: the test proves `install()` brings its own
  dependencies. No systemd is needed since nothing runs as a service.
- `tests/e2e/conftest.py`'s `debian_container` fixture builds that image, starts a container and
  yields its name; the whole module auto-skips (with a clear reason) if `podman` isn't installed or
  its machine/socket isn't reachable.
- `tests/e2e/test_tasks.py` invokes the real `pyinfra` CLI (via `run_pyinfra()`, a subprocess
  helper) against `@podman/<container>` running `tests/fixtures/tasks_install.py` /
  `tasks_uninstall.py`, then asserts on the result via `podman exec` (`node --version`, running a
  script, `npm`/`npx`, the reinstall skipping the download, a broken `node` being repaired, and
  everything gone after uninstall). pyinfra logs operations on **stderr**, so assertions on
  operation names must check `stdout + stderr`; a `not in result.stdout` check is always true.
  It downloads a real release from nodejs.org, so it needs network access.

CI (`.github/workflows/ci.yml`) installs `podman` via `apt-get` in the test job for exactly
this reason — skip that step and the e2e test still "passes" by doing nothing.

On macOS, a stopped podman machine (`podman machine start`) looks identical to podman being
absent — `_podman_available()` returns `False` either way and the module just skips.

`subprocess.run` calls where `check=` is supplied dynamically through `**kwargs` (see
`direct_bind()` in `tests/e2e/conftest.py`) need `# noqa: PLW1510` — ruff can't verify it
statically.

## CI and release

The CI/release layout is copied from [`proclet`](https://github.com/techcode-io/proclet) — check
it before changing these workflows or `scripts/release.py` (keep the two scripts diffable).

- `.github/workflows/ci.yml`: push to `main`, PRs and `workflow_call`; three chained jobs: `lint`,
  `test` (ubuntu × Python 3.12–3.15, installs podman) and `build` (`uv build`, uploads the `dist`
  artifact). Every job uses `uv sync --locked`; `actions/*` and
  `techcode-io/github-actions/*` are trusted and referenced by tag (`@v7`, `@setup-uv/v1`) so
  they update without pin bumps; any other third-party action stays pinned by SHA.
- Releases are cut by manually dispatching two workflows on `main`, each running a `poe` task of
  `scripts/release.py` (runs `git`, `uv` and `gh` through `proclet`, a dev dependency):
  1. `pre-release.yml` (input: `X.Y.Z`) runs `release:pre`: refuses an empty `## [Unreleased]`
     changelog section, moves its entries under `## [X.Y.Z] - <today>`, updates the link
     references, sets the version with `uv version` (keeps `uv.lock` in sync) and opens a PR from
     `feat/pre-release-vX.Y.Z`. Merge it before going on.
  2. `release.yml` (input: next version, `X.Y.Z-dev`) runs CI through `workflow_call`, tags the
     version, creates the GitHub release from its changelog entries, publishes `dist` to PyPI via
     trusted publishing (OIDC, GitHub environment `pypi`; the `publish` job must stay in
     `release.yml`, the publisher is bound to that file), then `release:post` opens a PR from
     `feat/post-release-vX.Y.Z-dev` setting the next version. Merge it too.
- `pyproject.toml`'s `version` is `X.Y.Z.dev0` between releases (`uv version` normalizes `-dev`).
- PRs opened with the workflow `GITHUB_TOKEN` (release PRs, Dependabot++) don't trigger `ci.yml`;
  `release.yml` runs CI itself before publishing.
- `CHANGELOG.md` (Keep a Changelog): add user-facing changes under `## [Unreleased]` as they land;
  the release script stamps the version and date.

## Conventions

- README/`.github/` scaffolding (badges, section layout, issue/PR templates, `dependabot.yml`,
  `labels.yml`, the CI shape) is deliberately copied from sibling `techcode-io` repos (`ignity`,
  `temply`) — check those before inventing new structure or wording.
- Commit titles must satisfy `.gitlint`: `type: subject` where type is one of
  `build|ci|docs|feat|fix|perf|refactor|test|chore|release`, 5-80 chars total; enforced by the
  commit-msg pre-commit hook.
