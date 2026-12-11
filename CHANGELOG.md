# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `install()`: an idempotent pyinfra deploy function that installs the `apt` prerequisites, downloads
  the official Node.js release tarball for the host architecture (`x64` or `arm64`) into a private
  temporary directory, verifies its checksum, swaps it into `/opt/nodejs` once unpacked (a failed
  upgrade keeps the previous install) and links `node`, `npm` and `npx` into `/usr/local/bin`.
- `NodeVersion`, a pyinfra fact reading the installed version, so `install()` skips the download
  when it already matches and reinstalls a `node` that cannot run.
- `uninstall()`: removes the binary links and the `/opt/nodejs` install directory.
- Support for Python 3.12 to 3.15, managing Debian and Ubuntu hosts.

[Unreleased]: https://github.com/techcode-io/pyinfra-node/commits/main
