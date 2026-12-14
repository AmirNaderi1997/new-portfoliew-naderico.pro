"""Playlist pages and time-limited HLS recordings."""
import re
import subprocess
import time
from urllib.parse import parse_qs, urljoin, urlsplit

import requests

from .backends import BackendError, DownloadResult, MediaTooLarge, ProbedFormat

LENGTHS = (30, 60, 300)


def playlist_id(raw):
    try:
        p = urlsplit(raw if "://" in raw else "https://" + raw)
        if p.scheme not in ("http", "https") or p.hostname not in (
            "youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"
        ) or p.path.rstrip("/") != "/playlist":
            return None
        key = parse_qs(p.query).get("list", [""])[0]
        return key if re.fullmatch(r"[a-zA-Z0-9_-]{10,100}", key) else None
    except ValueError:
        return None


def playlist(backend, key, page):
    start = (page - 1) * 25 + 1
    opts = dict(backend._base_opts(), noplaylist=False, skip_download=True,
                extract_flat="in_playlist", playliststart=start, playlistend=start+25,
                ignoreerrors=True, socket_timeout=12)
    info = backend._extract("https://www.youtube.com/playlist?list=" + key,
                            download=False, opts=opts)
    entries = info.get("entries") or []
    items = [{"id": x["id"], "title": str(x.get("title") or x["id"])[:160]}
             for x in entries[:25] if x and re.fullmatch(r"[a-zA-Z0-9_-]{11}", x.get("id",""))
             and x.get("availability") not in {"private", "premium_only", "subscriber_only"}]
    return {"title": str(info.get("title") or "Playlist")[:160],
            "items": items, "more": len(entries) > 25}


def tracks(info):
    streams = [x for x in info.get("formats", [])
               if x.get("protocol","").startswith("m3u8") and x.get("url")]
    videos = [x for x in streams if 0 < (x.get("height") or 0) <= 720]
    if not videos:
        raise BackendError("No compatible live video")
    video = max(videos, key=lambda x: (str(x.get("vcodec")).startswith("avc"), x["height"]))
    if video.get("acodec") != "none":
        return [video["url"]]
    audio = [x for x in streams if x.get("vcodec") == "none"]
    if not audio:
        raise BackendError("No compatible live audio")
    return [video["url"], audio[-1]["url"]]


def live_formats(info):
    tracks(info)
    return [ProbedFormat(f"live-{s}", "video", f"Live MP4 · {s} s", "mp4", f"live-{s}")
            for s in LENGTHS]


def fetch(url, hosts, proxy, limit, output=None):
    """Only request platform CDNs. Never pass network URLs to FFmpeg."""
    for _ in range(4):
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.username is not None or parsed.port not in (443,None)
                or not any((parsed.hostname or "").endswith("." + h) for h in hosts)):
            raise BackendError("Unexpected media host")
        with requests.get(url, stream=True, allow_redirects=False, timeout=(6,15),
                          proxies={"https": proxy} if proxy else {}) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers["Location"])
                continue
            r.raise_for_status()
            size = 0
            data = bytearray()
            for chunk in r.iter_content(65536):
                size += len(chunk)
                if size > limit:
                    raise MediaTooLarge()
                if output is None:
                    data.extend(chunk)
                else:
                    output.write(chunk)
            if not size:
                raise BackendError("Empty media")
            return data.decode() if output is None else size
    raise BackendError("Too many redirects")


def segments(text, url):
    seq, length = 0, 0
    for line in text.splitlines():
        if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            seq = int(line.split(":")[1])
        elif line.startswith("#EXTINF:"):
            length = float(line.split(":")[1].split(",")[0])
        elif line.startswith(("#EXT-X-KEY:", "#EXT-X-MAP:")):
            raise BackendError("Unsupported stream encoding")
        elif line and not line.startswith("#") and length > 0:
            yield seq, length, urljoin(url, line)
            seq += 1
            length = 0


def record(urls, dest, seconds, proxy, limit, progress, hosts=("googlevideo.com",)):
    if seconds not in LENGTHS:
        raise BackendError("Invalid recording duration")
    files = [dest / f"track{i}.ts" for i in range(len(urls))]
    elapsed = [0.] * len(files)
    cursor = [None] * len(files)
    deadline = time.monotonic() + seconds + 60
    target = dest / "recording.mp4"
    try:
        while min(elapsed) < seconds:
            if time.monotonic() > deadline:
                raise BackendError("Live stream stalled")
            changed = False
            for i, url in enumerate(urls):
                if elapsed[i] >= seconds:
                    continue
                manifest = fetch(url, hosts, proxy, 1024**2)
                parts = list(segments(manifest, url))
                if not parts:
                    raise BackendError("No live segments")
                if cursor[i] is None:
                    if not i:
                        first_seq = parts[-1][0]
                    cursor[i] = first_seq
                for seq, duration, link in parts:
                    if seq < cursor[i]:
                        continue
                    if seq != cursor[i]:
                        raise BackendError("Missing live segment")
                    with files[i].open("ab") as out:
                        limit -= fetch(link, hosts, proxy, limit, out)
                    changed = True
                    cursor[i] += 1
                    elapsed[i] += duration
                    progress(min(.95, min(elapsed)/seconds), "recording")
                    if elapsed[i] >= seconds:
                        break
                if "#EXT-X-ENDLIST" in manifest:
                    elapsed[i] = seconds
            if not changed:
                time.sleep(2)
        args = ["ffmpeg", "-nostdin", "-loglevel", "error"]
        for path in files:
            args += ["-protocol_whitelist", "file", "-format_whitelist", "mpegts,aac", "-i", str(path)]
        args += ["-map","0:v:0","-map",f"{len(files)-1}:a:0","-t",str(seconds),
                 "-c","copy","-bsf:a","aac_adtstoasc","-movflags","+faststart",str(target)]
        subprocess.run(args, timeout=60, check=True, capture_output=True)
        return DownloadResult(str(target),target.stat().st_size,"mp4","video/mp4")
    except Exception as exc:
        raise BackendError("Live capture failed") from exc
    finally:
        for path in files:
            path.unlink(missing_ok=True)
