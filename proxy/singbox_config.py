"""Generate a private sing-box configuration from VLESS_URI. Never commit its output."""
import json, os, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from uuid import UUID

def config_from_uri(uri):
    u = urlparse(uri)
    q = parse_qs(u.query)
    if u.scheme != "vless" or not u.hostname or not u.username:
        raise ValueError("A VLESS URI is required")
    UUID(u.username)
    if q.get("security") != ["tls"] or q.get("type") != ["ws"]:
        raise ValueError("VLESS WebSocket with TLS is required")
    if any(q.get(k, ["0"])[0] != "0" for k in ("insecure", "allowInsecure")):
        raise ValueError("TLS certificate verification must stay enabled")
    return {"log": {"level": "warn"}, "inbounds": [{"type": "socks", "listen": "0.0.0.0", "listen_port": 1080}],
            "outbounds": [{"type": "vless", "tag": "tunnel", "server": u.hostname,
                "server_port": u.port or 443, "uuid": u.username,
                "tls": {"enabled": True, "server_name": q.get("sni", [u.hostname])[0],
                        "insecure": False, "alpn": q.get("alpn", ["http/1.1"])[0].split(","),
                        "utls": {"enabled": True, "fingerprint": q.get("fp", ["chrome"])[0]}},
                "transport": {"type": "ws", "path": q.get("path", ["/"])[0],
                              "headers": {"Host": q.get("host", [u.hostname])[0]}}}]}

if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ".private/sing-box.json")
    config = config_from_uri(os.environ.get("VLESS_URI", ""))
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(config, f)
    target.chmod(0o600)
