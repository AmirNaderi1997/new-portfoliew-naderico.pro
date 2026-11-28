"""Turn a private VLESS_URI environment value into an ephemeral Xray config.

The URI stays in proxy/.env; this file contains no credentials. The generated JSON
lives only in the container's tmpfs and is never written to Docker logs.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def config_from_uri(uri: str) -> dict:
    parsed = urlparse(uri)
    params = parse_qs(parsed.query)
    if parsed.scheme != "vless" or not parsed.username or not parsed.hostname:
        raise ValueError("VLESS_URI is missing or invalid")
    network = params.get("type", ["tcp"])[0]
    if params.get("security") != ["tls"] or network not in {"tcp", "ws"}:
        raise ValueError("Only VLESS over TCP or WebSocket with TLS is supported")
    if params.get("insecure", ["0"])[0] != "0" or params.get("allowInsecure", ["0"])[0] != "0":
        raise ValueError("TLS verification must remain enabled")
    stream = {"network": network, "security": "tls", "tlsSettings": {
        "serverName": params.get("sni", [parsed.hostname])[0],
        "fingerprint": params.get("fp", ["chrome"])[0],
        "alpn": params.get("alpn", ["h2,http/1.1"])[0].split(","),
        "allowInsecure": False,
    }}
    if network == "ws":
        # The WebSocket Host header defaults to the TLS name, as v2rayN and Xray clients do.
        stream["wsSettings"] = {"path": params.get("path", ["/"])[0],
                                "host": params.get("host", [stream["tlsSettings"]["serverName"]])[0]}
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [{"listen": "0.0.0.0", "port": 1080, "protocol": "socks", "settings": {"auth": "noauth", "udp": False}}],
        "outbounds": [{
            "protocol": "vless",
            "settings": {"vnext": [{"address": parsed.hostname, "port": parsed.port or 443,
                                     "users": [{"id": parsed.username, "encryption": "none", "flow": params.get("flow", [""])[0]}]}]},
            "streamSettings": stream,
        }],
    }


if __name__ == "__main__":
    config = config_from_uri(os.environ.get("VLESS_URI", ""))
    path = Path("/tmp/xray.json")
    path.write_text(json.dumps(config), encoding="utf-8")
    path.chmod(0o600)
    # `--test` only validates the generated config, so a new URI can be checked before it goes live.
    mode = ["-test"] if "--test" in sys.argv[1:] else []
    subprocess.run(["/usr/local/bin/xray", "run", *mode, "-config", str(path)], check=True)
