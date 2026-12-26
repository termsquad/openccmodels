"""Credential-free readiness check for a clean, disposable Linux guest."""

import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile


def endpoint(host, path="/"):
    # Fresh direct connections. No proxies, cookies, client keys or redirects.
    conn = http.client.HTTPSConnection(host, timeout=8, context=ssl.create_default_context())
    try:
        conn.request("GET" if path != "/" else "HEAD", path)
        response = conn.getresponse()
        result = {"status": response.status}
        if path != "/" and response.status == 200:
            models = json.loads(response.read(2 << 20))["models"]
            result["eligible"] = sum(
                "/v1/messages" in m.get("supported_endpoints", [])
                and "tool-use" in m.get("features", [])
                for m in models
            )
        return result
    except socket.gaierror:
        return {"error": "dns"}
    except ssl.SSLError:
        return {"error": "tls"}
    except (OSError, http.client.HTTPException):
        return {"error": "connection"}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"error": "catalog"}
    finally:
        conn.close()


def preflight(binary):
    if os.getuid() == 0 or not binary.is_absolute() or (Path.cwd() / ".git").exists():
        raise SystemExit("Use an unprivileged disposable guest with its own CLI.")
    try:
        os.close(os.open("/dev/tty", os.O_RDWR))
        terminal = all(os.isatty(i) for i in range(3))
    except OSError:
        terminal = False
    with tempfile.TemporaryDirectory() as home:
        profile = Path(home) / "independent"
        profile.mkdir(mode=0o700)

        def cli(*args):
            result = subprocess.run(
                [binary, *args],
                cwd=home,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=15,
                check=False,
                env=dict(
                    HOME=home,
                    CLAUDE_CONFIG_DIR=str(profile),
                    PATH="/usr/bin:/bin",
                    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                ),
            )
            return result.stdout

        status = json.loads(cli("auth", "status", "--json"))
        checks = dict(
            pinned=cli("--version").startswith(b"2.1.354 "),
            subscription_option=b"--claudeai" in cli("auth", "login", "--help"),
            independent=status.get("loggedIn") is False
            and status.get("configDirectory") == str(profile),
            no_swap=len(Path("/proc/swaps").read_text().splitlines()) == 1,
            terminal=terminal,
            dependencies=all(shutil.which(x) for x in ("bwrap", "socat", "openssl")),
        )
    hosts = {
        name: endpoint(name)
        for name in ("api.anthropic.com", "claude.ai", "claude.com", "platform.claude.com")
    }
    hosts["api.cheaperinference.com"] = endpoint(
        "api.cheaperinference.com",
        "/public/models?view=compact&endpoint=%2Fv1%2Fmessages&feature=tool-use&limit=5",
    )
    checks["reachable"] = all(
        200 <= result.get("status", 0) < 400 or result.get("status") in (401, 404, 405)
        for result in hosts.values()
    )
    checks["public_catalog"] = bool(hosts["api.cheaperinference.com"].get("eligible"))
    # Even a PTY cannot establish who can see or record its input/output.
    print(json.dumps({"checks": checks, "https": hosts, "privacy_verified": False}, indent=2))
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    sys.exit(preflight(Path(sys.argv[1])))
