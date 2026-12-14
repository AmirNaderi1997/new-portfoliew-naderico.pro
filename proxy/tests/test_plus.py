from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.downloader import private_instagram as pi
from app.downloader.ig_dash import manifest
from app.downloader.youtube_extra import playlist_id, fetch, segments, tracks
from app.downloader.backends import BackendError, YtDlpBackend
from app.downloader.config import DownloaderSettings
from tests.test_downloader import make_client


def test_playlist(monkeypatch):
    backend = YtDlpBackend(DownloaderSettings())
    client = make_client({"youtube": backend})
    key = "PL123456789xyz"
    assert not playlist_id("https://fake.youtube.com/playlist?list="+key)
    def extract(url, download, opts):
        assert url == "https://www.youtube.com/playlist?list="+key
        assert opts["playliststart"] == 26 and opts["playlistend"] == 51
        return {"entries":[{"id":"M1GJI57YO8s"}, {"id":"../../bad"},None]}
    monkeypatch.setattr(backend,"_extract",extract)
    data = client.post("/dl/info?page=2",json={"url":"https://m.youtube.com/playlist?list="+key+"&si=test"})
    assert data.json()["items"] == [{"id":"M1GJI57YO8s","title":"M1GJI57YO8s"}]


def test_live():
    streams = [{"url":"video","height":360,"acodec":"none","protocol":"m3u8_native"},
               {"url":"audio","vcodec":"none","protocol":"m3u8_native"}]
    assert tracks({"formats":streams}) == ["video","audio"]
    assert list(segments("#EXT-X-MEDIA-SEQUENCE:81\n#EXTINF:4,\nx.ts","https://cdn/a")) == [(81,4,"https://cdn/x.ts")]
    with pytest.raises(BackendError):
        fetch("https://cdninstagram.com.example.org/test",pi.HOSTS,"",1234)


def test_dash():
    template = '<SegmentTemplate media="$RepresentationID$/$Time$" initialization="init"><SegmentTimeline><S t="30" d="2" r="1"/></SegmentTimeline></SegmentTemplate>'
    xml = '<MPD><Period>' + ''.join(f'<AdaptationSet contentType="{k}"><Representation id="{k}">{template}</Representation></AdaptationSet>' for k in ("video","audio")) + '</Period></MPD>'
    assert manifest(xml,"https://cdn/a")["audio"][1][-1] == (32,2,"https://cdn/audio/32")
    with pytest.raises(BackendError):
        manifest(xml.replace("<Period>","<Period><ContentProtection/>"),"https://cdn/a")


def test_auth(monkeypatch):
    loader = Mock()
    loader.login.side_effect = pi.ig.TwoFactorAuthRequiredException("test")
    monkeypatch.setattr(pi,"loader_for_login",lambda: loader)
    app = make_client({}).app
    origin = "https://naderico.pro"
    headers = {"origin":origin,"x-dl":"1"}
    with TestClient(app,base_url=origin,headers=headers) as a:
        def send(action,**data):
            return a.post("/dl/instagram/"+action,json=data)
        assert a.post("/dl/instagram/login",headers={"origin":"https://bad.example"},json={}).status_code==403
        assert send("download",url="test").status_code == 401
        r = send("login",username="test",password="fakeSecret")
        assert "fakeSecret" not in r.text and r.json()["state"]=="verify"
        assert "HttpOnly" in r.headers["set-cookie"]
        assert send("download",url="test").status_code==401
        assert send("verify",code="123456").json()["state"]=="ready"
        assert send("status").json()["state"]=="ready"
        cookie = a.cookies.get(pi.COOKIE)
        a.cookies.clear()
        assert send("download",url="test").status_code==401
        a.cookies.set(pi.COOKIE,cookie,domain="naderico.pro")
        assert send("logout").status_code==200
        a.cookies.set(pi.COOKIE,cookie,domain="naderico.pro")
        assert send("download",url="test").status_code==401


@pytest.mark.parametrize("kind", ["reel/Ab12345","p/Ab12345","stories/person/123","person/live"])
@pytest.mark.parametrize("following",[False,True])
def test_follow(kind,following,tmp_path,monkeypatch):
    profile = Obj(userid=7,followed_by_viewer=following)
    monkeypatch.setattr(pi.ig.Profile,"from_username",lambda *a:profile)
    post = Obj(owner_id=7,owner_username="person",typename="GraphVideo",is_video=True,
               video_url="https://cdn.example/fake",mediaid=123)
    monkeypatch.setattr(pi.ig.Post,"from_shortcode",lambda *a:post)
    loader = Mock()
    loader.get_stories.return_value = [Obj(get_items=lambda:[post])]
    loader.context.get_iphone_json.return_value = {"broadcast":{"hls_playback_url":"https://test"}}
    def fake_fetch(link,hosts,proxy,limit,file):
        return file.write(b"fixture")
    monkeypatch.setattr(pi,"fetch",fake_fetch)
    monkeypatch.setattr(pi,"record",lambda *args:Obj(file_path=str(tmp_path/"live.mp4")))
    def run():
        return pi.private_file(loader,"https://www.instagram.com/"+kind+"/",tmp_path,DownloaderSettings())
    if not following:
        with pytest.raises(pi.HTTPException) as e:
            run()
        assert e.value.status_code==403 and not list(tmp_path.iterdir())
    else:
        assert run().suffix == ".mp4"
