"""Authenticated Instagram. One in-memory loader per browser, no shared media rows."""
import asyncio
import json
import re
import secrets
import tempfile
import time
import zipfile
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import instaloader as ig
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask

from .db import UsageExceeded, hash_ip
from .youtube_extra import fetch, record

COOKIE = "__Host-dl-ig"
HOSTS = ("cdninstagram.com", "fbcdn.net", "instagram.com")
NAME = re.compile(r"[a-zA-Z0-9._]{1,30}")


@dataclass
class Session:
    loader: ig.Instaloader
    expires: float
    pending: bool
    busy: bool = False


def loader_for_login():
    loader = ig.Instaloader(quiet=True, max_connection_attempts=1, request_timeout=15,
                            save_metadata=False, download_comments=False)
    loader.context.error = lambda *a, **kw: None
    return loader


def followed(loader, name):
    profile = ig.Profile.from_username(loader.context, name)
    if not profile.followed_by_viewer:
        raise HTTPException(403, "follow")
    return profile


def private_file(loader, raw, folder, settings):
    from .router import _resolve_media
    p = urlsplit(raw)
    if p.scheme != "https" or p.hostname not in ("www.instagram.com","instagram.com","m.instagram.com"):
        raise HTTPException(422, "link")
    bits = p.path.strip("/").split("/")
    limit = settings.max_file_bytes
    proxy = settings.proxy_url
    if len(bits) == 2 and bits[1] == "live" and NAME.fullmatch(bits[0]):
        profile = followed(loader, bits[0])
        data = loader.context.get_iphone_json(f"api/v1/feed/user/{profile.userid}/story/", {})
        broadcast = data.get("broadcast") or {}
        if str((broadcast.get("broadcast_owner") or {}).get("pk", profile.userid)) != str(profile.userid):
            raise HTTPException(403, "follow")
        dash = broadcast.get("dash_playback_url") or broadcast.get("dash_abr_playback_url")
        if dash:
            from .ig_dash import capture
            return capture(dash, folder, proxy, limit, HOSTS)
        url = broadcast.get("hls_playback_url")
        if not url:
            raise HTTPException(404, "live")
        return Path(record([url], folder, 30, proxy, limit, lambda *a: None, HOSTS).file_path)
    if bits[0] == "stories":
        if len(bits) != 3 or not NAME.fullmatch(bits[1]) or not bits[2].isdigit():
            raise HTTPException(422, "link")
        profile = followed(loader, bits[1])
        items = [item for story in loader.get_stories([profile.userid]) for item in story.get_items()
                 if str(item.mediaid) == bits[2] and item.owner_id == profile.userid]
        if not items:
            raise HTTPException(404, "story")
    else:
        item = _resolve_media(raw, proxy)
        if item.source != "instagram":
            raise HTTPException(422, "link")
        post = ig.Post.from_shortcode(loader.context, item.source_id)
        profile = followed(loader, post.owner_username)
        if post.owner_id != profile.userid:
            raise HTTPException(403, "follow")
        items = list(post.get_sidecar_nodes()) if post.typename == "GraphSidecar" else [post]
    if not 1 <= len(items) <= 20:
        raise HTTPException(404, "media")
    files = []
    for i, item in enumerate(items):
        link = item.video_url if item.is_video else getattr(item, "display_url", None) or item.url
        path = folder / (f"item-{i+1}" + (".mp4" if item.is_video else ".jpg"))
        with path.open("wb") as out:
            limit -= fetch(link, HOSTS, proxy, limit, out)
        files.append(path)
    if len(files) == 1:
        return files[0]
    archive = folder / "instagram.zip"
    with zipfile.ZipFile(archive, "w") as z:
        for path in files:
            z.write(path, path.name)
    return archive


def private_router(settings, store, client_ip):
    router = APIRouter(prefix="/instagram")
    sessions = {}
    attempts = defaultdict(deque)
    slots = asyncio.Semaphore(2)

    def expire():
        now = time.monotonic()
        for key, session in list(sessions.items()):
            if session.expires <= now and not session.busy:
                sessions.pop(key).loader.close()

    async def reaper():
        while True:
            await asyncio.sleep(30)
            expire()

    cleanup = None

    @router.post("/{action}")
    async def instagram(action: str, request: Request):
        nonlocal cleanup
        if request.headers.get("origin") != "https://naderico.pro" or request.headers.get("x-dl") != "1":
            raise HTTPException(403, "origin")
        if action not in ("login", "verify", "logout", "download", "status"):
            raise HTTPException(404)
        if request.headers.get("content-type") != "application/json" or not 0 < int(request.headers.get("content-length") or 0) <= 4096:
            raise HTTPException(400)
        try:
            body = json.loads(await request.body())
            if not isinstance(body, dict) or not all(isinstance(v,str) for v in body.values()):
                raise ValueError()
        except ValueError:
            raise HTTPException(400) from None
        expire()
        if cleanup is None or cleanup.done():
            cleanup = asyncio.create_task(reaper())
        token = request.cookies.get(COOKIE,"")
        current = sessions.get(token)
        response = JSONResponse({"state":"ready"}, headers={"Cache-Control":"no-store"})
        if action == "status":
            state = "off" if not current else "verify" if current.pending else "ready"
            return JSONResponse({"state":state}, headers={"Cache-Control":"no-store"})
        if current and current.busy:
            raise HTTPException(409, "busy")
        if action == "logout":
            if current:
                sessions.pop(token).loader.close()
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
            return response
        ip = hash_ip(client_ip(request), settings.ip_salt)
        if action != "login" and (not current or current.pending != (action=="verify")):
            raise HTTPException(401, "login")
        if slots.locked():
            raise HTTPException(429, "busy")
        if action in ("login","verify"):
            now = time.monotonic()
            for key in list(attempts):
                if attempts[key][-1] < now - 900:
                    del attempts[key]
            for key, cap in ((ip,5),("all",40)):
                q = attempts[key]
                while q and q[0] < now - 900:
                    q.popleft()
                if len(q) >= cap or len(sessions) >= 64:
                    raise HTTPException(429, "limit")
                q.append(now)
        async with slots:
            if current:
                current.busy = True
            try:
                if action == "download":
                    store.check_and_record_usage(ip, per_ip_per_day=settings.per_ip_per_day,
                                                 global_per_day=settings.global_per_day)
                    tmp = tempfile.TemporaryDirectory()
                    try:
                        path = await asyncio.to_thread(private_file, current.loader, body.get("url",""),
                                                       Path(tmp.name), settings)
                        return FileResponse(path, filename="instagram"+path.suffix,
                                            headers={"Cache-Control":"private, no-store"},
                                            background=BackgroundTask(tmp.cleanup))
                    except Exception:
                        tmp.cleanup()
                        store.refund_usage(ip)
                        raise
                if action == "login":
                    user = body.get("username","")
                    if not NAME.fullmatch(user) or not body.get("password"):
                        raise HTTPException(422, "login")
                    loader = loader_for_login()
                    pending = False
                    try:
                        await asyncio.to_thread(loader.login, user, body.pop("password"))
                    except ig.TwoFactorAuthRequiredException:
                        pending = True
                        response = JSONResponse({"state":"verify"}, headers={"Cache-Control":"no-store"})
                    except Exception:
                        loader.close()
                        raise
                else:
                    if not re.fullmatch(r"[0-9]{6,8}", body.get("code","")):
                        raise HTTPException(422, "code")
                    loader = current.loader
                    await asyncio.to_thread(loader.two_factor_login, body.pop("code"))
                    pending = False
                if current:
                    sessions.pop(token)
                    if current.loader is not loader:
                        current.loader.close()
                key = secrets.token_urlsafe(32)
                ttl = 180 if pending else 900
                sessions[key] = Session(loader, time.monotonic()+ttl, pending)
                response.set_cookie(COOKIE,key,secure=True,httponly=True,samesite="strict",max_age=ttl)
                return response
            except UsageExceeded:
                raise HTTPException(429,"limit") from None
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(502,"media" if action=="download" else "login") from None
            finally:
                if current:
                    current.busy = False
    return router
