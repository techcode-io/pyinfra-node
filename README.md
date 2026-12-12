<h1 align="center">Pyinfra Node</h1>

<p align="center">
  <i align="center">Install and uninstall Node.js from official release tarballs with pyinfra.</i>
</p>

<h4 align="center">
  <a href="https://pypi.org/project/pyinfra-node/">
    <img src="https://img.shields.io/pypi/v/pyinfra-node?style=flat-square" alt="pypi version" style="height: 20px;">
  </a>
  <a href="https://pypi.org/project/pyinfra-node/">
    <img src="https://img.shields.io/pypi/pyversions/pyinfra-node?style=flat-square" alt="python versions" style="height: 20px;">
  </a>
  <a href="https://github.com/techcode-io/pyinfra-node/actions/workflows/ci.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/techcode-io/pyinfra-node/ci.yml?branch=main&label=ci&style=flat-square" alt="continuous integration" style="height: 20px;">
  </a>
  <a href="https://github.com/techcode-io/pyinfra-node/graphs/contributors">
    <img src="https://img.shields.io/github/contributors-anon/techcode-io/pyinfra-node?color=yellow&style=flat-square" alt="contributors" style="height: 20px;">
  </a>
  <a href="https://opensource.org/licenses/Apache-2.0">
    <img src="https://img.shields.io/badge/apache%202.0-blue.svg?style=flat-square&label=license" alt="license" style="height: 20px;">
  </a>
  <br>
</h4>

- [Source](https://github.com/techcode-io/pyinfra-node)
- [Changelog](https://github.com/techcode-io/pyinfra-node/blob/main/CHANGELOG.md)
- [Issues](https://github.com/techcode-io/pyinfra-node/issues)
- [Contact](mailto:adrien.mannocci@gmail.com)
- [Maintained by techcode.io](https://techcode.io)

## :package: Prerequisites

- Python 3.12 or newer and [pyinfra](https://pyinfra.com) 3.x on the machine running the deploy.
- Debian or Ubuntu target hosts (`apt`, glibc 2.28 or newer) on `x86_64` or `aarch64`.

## :sparkles: Features

- Idempotent `install()`: installs Node.js, `npm` and `npx` from the official
  [nodejs.org](https://nodejs.org/en/download) release tarballs, with no third-party apt repository.
- Installs everything the host needs to download, verify and run the release, and checks the archive
  against the published `SHASUMS256.txt`.
- Picks the `linux-x64` or `linux-arm64` release automatically from the host architecture.
- Skips re-downloading the release when the installed version already matches, using a pyinfra fact.
- `uninstall()` removes the install directory and the binary links.
- Deploy functions only, no CLI: import it into any [pyinfra](https://pyinfra.com) project.

## :dart: Motivation

- We needed to install Node.js the same way across every server we operate, without depending on
  the NodeSource apt repository.
- The solution should be reusable across pyinfra projects instead of copy-pasted between deploy scripts.
- The solution should be idempotent and skip work that has already been done.

## 📖 Usage

### How it works

- `install()` and `uninstall()` are [pyinfra](https://pyinfra.com) deploy functions, wrapped with `@deploy(...)`.
- They take explicit keyword arguments instead of reading `host.data`, so any inventory can use them.
- `install()` installs the prerequisites with `apt` (`DEFAULT_PREREQUISITES`: `ca-certificates`, `curl`,
  `libatomic1`, `libstdc++6`, `tar`, `xz-utils`).
- It then reads the archive checksum from the release's `SHASUMS256.txt` (fetched by the machine running pyinfra),
  downloads `node-v<version>-linux-<arch>.tar.xz` from `https://nodejs.org/dist/` into `/var/cache/pyinfra-node`,
  verifies it, unpacks the release into `/opt/nodejs`, deletes the archive and links `node`, `npm` and `npx` into
  `/usr/local/bin`. A leftover archive from a failed run is downloaded again if its checksum does not match.
- Before downloading, it checks the currently installed version using a pyinfra fact and skips the download entirely if
  it already matches. A `node` that is present but cannot run counts as not installed, so `install()` repairs it.
- Installing another version unpacks it next to `/opt/nodejs` and swaps it in only once complete: if the download,
  checksum or unpack fails, the previous install keeps working.
- `uninstall()` removes the links from `/usr/local/bin`, the `/opt/nodejs` directory and `/var/cache/pyinfra-node`. It leaves the prerequisites
  installed, since other software may use them.

### How to install Node.js

- Add it to your pyinfra project from [PyPI](https://pypi.org/project/pyinfra-node/).

```bash
uv add pyinfra-node
# or
pip install pyinfra-node
```

- Then call `install()` from a deploy script.

```python
from pyinfra_node import install

install()
```

### How to uninstall Node.js

- Call `uninstall()` from a deploy script.

```python
from pyinfra_node import uninstall

uninstall()
```

### How to customize the install

- `install()` accepts the Node.js release version to install; it defaults to the latest LTS release at the time this
  package was released.

```python
from pyinfra_node import install

install(
    version="26.15.0",
)
```

| Function  | Parameter | Default   | Description                                   |
|-----------|-----------|-----------|-----------------------------------------------|
| `install` | `version` | `26.15.0` | Node.js release version to download (no `v`)  |

- Global packages installed with `npm install -g` go to `/opt/nodejs/lib/node_modules` and are removed by
  `uninstall()` or by installing another version; their executables land in `/opt/nodejs/bin`, which is not linked
  into `/usr/local/bin`.

## :heart: Contributing

If you find this project useful here's how you can help, please click the :eye: **Watch** button to avoid missing
notifications about new versions, and give it a :star2: **GitHub Star**!

You can also contribute by:

- Reading the [contributing guide](CONTRIBUTING.md) to set up the project, lint, format and test.
- Sending a [Pull Request](https://github.com/techcode-io/pyinfra-node/pulls) with your awesome new features
  and bug fixed.
- Be part of the community and help resolve [Issues](https://github.com/techcode-io/pyinfra-node/issues).

## 🧾 License

The `pyinfra-node` project is free and open-source software licensed under the Apache-2.0 license.
