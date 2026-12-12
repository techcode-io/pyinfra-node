from functools import cache
from types import MappingProxyType
from typing import Final
from urllib.request import urlopen

from pyinfra.api import deploy
from pyinfra.context import host
from pyinfra.facts.server import Arch
from pyinfra.operations import apt, files, server

from pyinfra_node.facts import INSTALL_DIR, NodeVersion

BIN_DIR: Final[str] = "/usr/local/bin"
DIST_URL: Final[str] = "https://nodejs.org/dist"
BINARIES: Final[tuple[str, ...]] = ("node", "npm", "npx")
# Holds the downloaded archive until it is unpacked.
CACHE_DIR: Final[str] = "/var/cache/pyinfra-node"
STAGING_DIR: Final[str] = f"{INSTALL_DIR}.new"
PREVIOUS_DIR: Final[str] = f"{INSTALL_DIR}.old"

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


@cache
def _release_sha256(version: str, archive: str) -> str:
    """
    Read the archive's SHA-256 from the release's `SHASUMS256.txt`, on the machine running pyinfra.

    Knowing the checksum before anything runs on the host lets `files.download` both verify the
    download and reject a stale or tampered file already at its destination. Cached so a deploy
    against many hosts fetches it once per version.
    """
    url = f"{DIST_URL}/v{version}/SHASUMS256.txt"
    with urlopen(url, timeout=30) as response:
        shasums = response.read().decode()
    for line in shasums.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1] == archive:
            return fields[0]
    raise ValueError(f"{archive} is not listed in {url}")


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
        archive = f"node-v{version}-linux-{_node_arch()}.tar.xz"
        archive_path = f"{CACHE_DIR}/{archive}"
        # A root-owned directory, not /tmp, for both the download and curl's temporary file:
        # another local user cannot plant either, and the checksum rejects any stale leftover.
        files.directory(
            name=f"Create {CACHE_DIR}",
            path=CACHE_DIR,
            mode="700",
        )
        files.download(
            name="Download Node.js release",
            src=f"{DIST_URL}/v{version}/{archive}",
            dest=archive_path,
            sha256sum=_release_sha256(version, archive),
            temp_dir=CACHE_DIR,
        )
        # Unpack next to INSTALL_DIR and only swap it in once complete, so a failed upgrade keeps
        # the previous install working. Commands run in order and stop at the first failure.
        server.shell(
            name="Install Node.js release",
            commands=[
                f"rm -rf {STAGING_DIR} {PREVIOUS_DIR}",
                f"mkdir {STAGING_DIR}",
                f"tar -xJf {archive_path} --strip-components=1 --no-same-owner -C {STAGING_DIR}",
                f"if [ -e {INSTALL_DIR} ]; then mv {INSTALL_DIR} {PREVIOUS_DIR}; fi",
                f"mv {STAGING_DIR} {INSTALL_DIR}",
                f"rm -rf {PREVIOUS_DIR} {archive_path}",
            ],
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

    for path in (INSTALL_DIR, STAGING_DIR, PREVIOUS_DIR, CACHE_DIR):
        files.directory(
            name=f"Remove {path}",
            path=path,
            present=False,
        )
