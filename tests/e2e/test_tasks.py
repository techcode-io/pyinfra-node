from pyinfra_node import DEFAULT_VERSION
from pyinfra_node.tasks import CACHE_DIR
from tests.e2e.conftest import podman_exec, run_pyinfra


def assert_podman_exec(container: str, command: str, expected: int = 0) -> None:
    assert podman_exec(container, command).returncode == expected


def test_install_then_uninstall(debian_container: str) -> None:
    install_result = run_pyinfra(debian_container, "tasks_install.py")
    assert install_result.returncode == 0, install_result.stdout + install_result.stderr

    for binary in ("node", "npm", "npx"):
        assert_podman_exec(debian_container, f"test -L /usr/local/bin/{binary}")
    assert (
        podman_exec(debian_container, "node --version").stdout.strip()
        == f"v{DEFAULT_VERSION}"
    )
    assert (
        podman_exec(debian_container, "node -e 'console.log(1 + 1)'").stdout.strip()
        == "2"
    )
    assert_podman_exec(debian_container, "npm --version")
    assert_podman_exec(debian_container, "npx --version")
    # The archive (and curl's temporary file) are removed once the release is installed.
    assert podman_exec(debian_container, f"ls -A {CACHE_DIR}").stdout == ""

    # Reinstalling the same version should skip the download entirely: the NodeVersion fact
    # detects the installed release already matches, so the download operations are never even
    # added to the operation graph.
    reinstall_result = run_pyinfra(debian_container, "tasks_install.py")
    assert reinstall_result.returncode == 0, (
        reinstall_result.stdout + reinstall_result.stderr
    )
    # pyinfra logs operations on stderr.
    assert "Download Node.js release" not in (
        reinstall_result.stdout + reinstall_result.stderr
    )

    # A leftover from a failed run (a truncated or tampered archive) must not be trusted: its
    # checksum does not match, so it is downloaded again.
    assert_podman_exec(
        debian_container,
        'case "$(uname -m)" in aarch64|arm64) arch=arm64 ;; *) arch=x64 ;; esac'
        f" && echo bogus > {CACHE_DIR}/node-v{DEFAULT_VERSION}-linux-$arch.tar.xz",
    )

    # An install whose binary exists but cannot run is detected as missing and repaired.
    assert_podman_exec(
        debian_container, "printf '#!/bin/sh\\nexit 127\\n' > /opt/nodejs/bin/node"
    )
    assert_podman_exec(debian_container, "node --version", expected=127)
    repair_result = run_pyinfra(debian_container, "tasks_install.py")
    assert repair_result.returncode == 0, repair_result.stdout + repair_result.stderr
    assert "Download Node.js release" in (repair_result.stdout + repair_result.stderr)
    assert (
        podman_exec(debian_container, "node --version").stdout.strip()
        == f"v{DEFAULT_VERSION}"
    )
    assert_podman_exec(debian_container, "test -e /opt/nodejs.new", expected=1)
    assert_podman_exec(debian_container, "test -e /opt/nodejs.old", expected=1)
    assert podman_exec(debian_container, f"ls -A {CACHE_DIR}").stdout == ""

    uninstall_result = run_pyinfra(debian_container, "tasks_uninstall.py")
    assert uninstall_result.returncode == 0, (
        uninstall_result.stdout + uninstall_result.stderr
    )

    for binary in ("node", "npm", "npx"):
        assert_podman_exec(
            debian_container, f"test -e /usr/local/bin/{binary}", expected=1
        )
        assert_podman_exec(
            debian_container, f"test -L /usr/local/bin/{binary}", expected=1
        )
    assert_podman_exec(debian_container, "test -d /opt/nodejs", expected=1)
    assert_podman_exec(debian_container, f"test -d {CACHE_DIR}", expected=1)
