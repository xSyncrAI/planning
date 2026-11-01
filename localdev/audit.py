"""Validate live port/mount boundaries without printing inspected configuration."""

import json
import sys


def audit(containers):
    seen = set()
    for container in containers:
        service = container["Config"]["Labels"]["com.docker.compose.service"]
        seen.add(service)
        for bindings in (container["HostConfig"].get("PortBindings") or {}).values():
            for binding in bindings or []:
                assert binding["HostIp"] == "127.0.0.1", "Non-loopback binding"
        if service in ("scanner", "mailpit"):
            private_port = "3310/tcp" if service == "scanner" else "1025/tcp"
            assert not (container["HostConfig"].get("PortBindings") or {}).get(
                private_port
            )
        if service in ("frontend", "workflow"):
            assert not container["Mounts"], "Unexpected private mount"
        if service == "api":
            assert {m["Destination"] for m in container["Mounts"]} == {
                "/data/quarantine",
                "/data/evidence",
                "/run/secrets/account_auth",
            }
            auth = next(
                m
                for m in container["Mounts"]
                if m["Destination"] == "/run/secrets/account_auth"
            )
            assert not auth["RW"], "Auth capability mount must be read-only"
        assert not any(
            "PASSWORD=" in v or "ADMIN_URL=" in v
            for v in container["Config"].get("Env", [])
        ), "Credential in environment"
    assert seen == {"frontend", "api", "workflow", "postgres", "mailpit", "scanner"}
    print(
        "PASS live audit: loopback ports, private SMTP/scanner, "
        "isolated mounts and no credential environment values"
    )


if __name__ == "__main__":
    audit(json.load(sys.stdin))
