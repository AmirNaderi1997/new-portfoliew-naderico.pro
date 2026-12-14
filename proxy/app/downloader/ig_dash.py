"""Short clear-DASH live captures. Resolve each segment against the CDN allowlist."""
import subprocess
import time
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

from .backends import BackendError
from .youtube_extra import fetch


def manifest(xml, url):
    if "<!" in xml:
        raise BackendError()
    root = ET.fromstring(xml)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    if root.find(".//ContentProtection") is not None:
        raise BackendError()
    period = root.find("Period")
    streams = {}
    for group in period.findall("AdaptationSet"):
        for rep in group.findall("Representation"):
            kind = rep.get("mimeType", group.get("mimeType", group.get("contentType",""))).split("/")[0]
            if kind not in ("video","audio") or kind in streams:
                continue
            base = url
            for node in (root,period,group,rep):
                base = urljoin(base, node.findtext("BaseURL") or "")
            template = rep.find("SegmentTemplate")
            if template is None:
                template = group.find("SegmentTemplate")
            if template is None:
                continue
            scale = int(template.get("timescale","1"))
            number = int(template.get("startNumber","1"))
            stamp = 0

            def expand(key):
                path = template.attrib[key].replace("$RepresentationID$",rep.get("id",""))
                path = path.replace("$Bandwidth$",rep.get("bandwidth",""))
                return urljoin(base,path.replace("$Time$",str(stamp)).replace("$Number$",str(number)))

            init = expand("initialization")
            parts = []
            for part in template.findall("SegmentTimeline/S"):
                stamp = int(part.get("t",stamp))
                duration = int(part.attrib["d"])
                repeat = int(part.get("r","0"))
                if not 0 <= repeat <= 2048 or len(parts)+repeat > 4096 or duration <= 0:
                    raise BackendError()
                for _ in range(repeat+1):
                    parts.append((stamp, duration/scale, expand("media")))
                    number += 1
                    stamp += duration
            if parts:
                streams[kind] = (init,parts)
    if len(streams) != 2:
        raise BackendError()
    return streams


def capture(url, folder, proxy, limit, hosts):
    deadline = time.monotonic()+80
    seen = {}
    length = {"video":0.0, "audio":0.0}
    while min(length.values()) < 30:
        if time.monotonic() > deadline:
            raise BackendError()
        data = manifest(fetch(url, hosts, proxy, 512*1024),url)
        for kind, (init, parts) in data.items():
            if length[kind] >= 30:
                continue
            with (folder / kind).open("ab") as out:
                if kind not in seen:
                    limit -= fetch(init, hosts, proxy, limit, out)
                    parts = parts[-1:]
                for stamp, duration, path in parts:
                    if stamp <= seen.get(kind,-1):
                        continue
                    limit -= fetch(path, hosts, proxy, limit, out)
                    seen[kind] = stamp
                    length[kind] += duration
        time.sleep(1)
    target = folder / "live.mp4"
    args = ["ffmpeg","-nostdin","-loglevel","error"]
    for kind in ("video","audio"):
        args += ["-protocol_whitelist","file","-f","mov","-i",str(folder/kind)]
    subprocess.run(args + ["-map","0:v:0","-map","1:a:0","-t","30","-c","copy",str(target)],
                   check=True, timeout=30, capture_output=True)
    return target
