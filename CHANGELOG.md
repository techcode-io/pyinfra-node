# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-12

### Added

- `install()`: an idempotent pyinfra deploy function that installs the `apt` prerequisites, downloads
  the official Node.js release tarball for the host architecture (`x64` or `arm64`) into
  `/var/cache/pyinfra-node`, verifies it against the release's `SHASUMS256.txt` (fetched by the
  machine running pyinfra, so it must reach nodejs.org), swaps it into `/opt/nodejs` once unpacked (a failed
  upgrade keeps the previous install) and links `node`, `npm` and `npx` into `/usr/local/bin`.
- `NodeVersion`, a pyinfra fact reading the installed version, so `install()` skips the download
  when it already matches and reinstalls a `node` that cannot run.
- `uninstall()`: removes the binary links, the `/opt/nodejs` install directory and the download
  cache.
- Support for Python 3.12 to 3.15, managing Debian and Ubuntu hosts.

[Unreleased]: https://github.com/techcode-io/pyinfra-node/compare/0.1.0...HEAD
[0.1.0]: https://github.com/techcode-io/pyinfra-node/releases/tag/0.1.0
