import re
from typing import Final

from pyinfra.api import FactBase

INSTALL_DIR: Final[str] = "/opt/nodejs"
NODE_PATH: Final[str] = f"{INSTALL_DIR}/bin/node"

_VERSION_MATCHER = re.compile(r"^v(?P<version>\d+\.\d+\.\d+\S*)$", re.MULTILINE)


class NodeVersion(FactBase):
    """
    Returns the currently installed Node.js version (eg ``24.11.1``), or ``None`` if Node.js is not
    installed.
    """

    def command(self) -> str:
        # `|| true`: a binary that exists but cannot run (missing shared library, half-extracted
        # release) must read as "not installed" so install() repairs it, not fail the fact.
        return f"{NODE_PATH} --version 2>&1 || true"

    def requires_command(self) -> str:
        return NODE_PATH

    def process(self, output) -> str | None:
        match = _VERSION_MATCHER.search("\n".join(output))
        return match.group("version") if match else None
