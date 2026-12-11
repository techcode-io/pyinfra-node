from types import MappingProxyType
from typing import Final

from pyinfra.api import deploy
from pyinfra.context import host
from pyinfra.facts.server import Arch
from pyinfra.operations import apt, files, server

from pyinfra_node.facts import INSTALL_DIR, NodeVersion

BIN_DIR: Final[str] = "/usr/local/bin"
DIST_URL: Final[str] = "https://nodejs.org/dist"
BINARIES: Final[tuple[str, ...]] = ("node", "npm", "npx")

DEFAULT_VERSION: Final[str] = "26.15.0"
# Packages needed to download, verify and unpack the release (ca-certificates, curl, tar,
# xz-utils) and to run it: the official binaries link dynamically against libatomic and libstdc++.
DEFAULT_PREREQUISITES: Final[tuple[str, ...]] = (
    "ca-certificates",
    "curl",
    "libatomic1",
    "libstdc++6",
    "tar",
    "xz-utils",
)

# `uname -m` output -> nodejs.org release architecture.
_ARCHES = MappingProxyType(
    {
        "x86_64": "x64",
        "amd64": "x64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }
)


def _node_arch() -> str:
    machine = host.get_fact(Arch)
    try:
        return _ARCHES[machine]
    except KeyError:
        raise ValueError(
            f"Unsupported architecture {machine!r}: Node.js releases are only installed for "
            f"{', '.join(sorted(set(_ARCHES)))}"
        ) from None


def _install_script(version: str, arch: str) -> str:
    """
    Build the shell script installing a Node.js release into INSTALL_DIR.

    It runs as a single operation so that every step shares one private scratch directory:
    - `mktemp -d` gives a fresh, root-owned directory on every run, so nothing left behind by a
      failed run (or planted by another local user) is ever reused or trusted;
    - the archive is checked against the release's `SHASUMS256.txt` before it is unpacked;
    - the release is unpacked next to INSTALL_DIR and only swapped in once complete, so a failed
      upgrade keeps the previous install working.
    """
    archive = f"node-v{version}-linux-{arch}.tar.xz"
    release_url = f"{DIST_URL}/v{version}"
    staging_dir = f"{INSTALL_DIR}.new"
    previous_dir = f"{INSTALL_DIR}.old"
    return f"""set -eu
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 -o "$tmp/{archive}" {release_url}/{archive}
curl -fsSL --retry 3 -o "$tmp/SHASUMS256.txt" {release_url}/SHASUMS256.txt
cd "$tmp"
awk -v f={archive} '$2 == f' SHASUMS256.txt | sha256sum -c -
rm -rf {staging_dir} {previous_dir}
mkdir -p {staging_dir}
tar -xJf "$tmp/{archive}" --strip-components=1 --no-same-owner -C {staging_dir}
if [ -e {INSTALL_DIR} ]; then mv {INSTALL_DIR} {previous_dir}; fi
mv {staging_dir} {INSTALL_DIR}
rm -rf {previous_dir}"""


@deploy("Install Node.js")
def install(version: str = DEFAULT_VERSION):
    apt.packages(
        name="Install Node.js prerequisites",
        packages=list(DEFAULT_PREREQUISITES),
        update=True,
        cache_time=3600,
        no_recommends=True,
    )

    if host.get_fact(NodeVersion) != version:
        server.shell(
            name="Download, verify and install Node.js release",
            commands=[_install_script(version, _node_arch())],
        )

    for binary in BINARIES:
        files.link(
            name=f"Link {binary} into {BIN_DIR}",
            path=f"{BIN_DIR}/{binary}",
            target=f"{INSTALL_DIR}/bin/{binary}",
        )


@deploy("Uninstall Node.js")
def uninstall():
    for binary in BINARIES:
        files.link(
            name=f"Remove {binary} link from {BIN_DIR}",
            path=f"{BIN_DIR}/{binary}",
            present=False,
        )

    for path in (INSTALL_DIR, f"{INSTALL_DIR}.new", f"{INSTALL_DIR}.old"):
        files.directory(
            name=f"Remove {path}",
            path=path,
            present=False,
        )
