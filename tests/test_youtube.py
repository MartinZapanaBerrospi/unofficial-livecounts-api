"""YouTube Data API v3 simulada con respuestas en el formato real (los números llegan como texto)."""

import httpx
import pytest

from conftest import Recorder
from unofficial_livecounts_api import (
    ApiKeyError,
    MissingApiKeyError,
    NotFoundError,
    QuotaExceededError,
    UpstreamError,
    YouTube,
)

KEY = "AIza-clave-de-prueba"
MRBEAST = "UCX6OQ3DkcsbYNE6H8uQQuVA"
GAMING = "UCIPPMRA040LQr5QPyJEbmXA"


def channel(cid, title, subs="519000000", hidden=False, handle="@mrbeast"):
    return {
        "kind": "youtube#channel", "id": cid,
        "snippet": {"title": title, "customUrl": handle,
                    "thumbnails": {"default": {"url": f"https://yt3.ggpht.com/{cid}=s88"},
                                   "medium": {"url": f"https://yt3.ggpht.com/{cid}=s240"}}},
        "statistics": {"viewCount": "140706858532", "videoCount": "1003", "hiddenSubscriberCount": hidden,
                       **({} if hidden else {"subscriberCount": subs})},
    }


def video(vid, title="Despacito", likes="56688990", comments="4395127"):
    stats = {"viewCount": "9128583063"}
    if likes is not None:
        stats["likeCount"] = likes
    if comments is not None:
        stats["commentCount"] = comments
    return {"id": vid, "snippet": {"title": title, "channelTitle": "LuisFonsiVEVO",
                                   "thumbnails": {"medium": {"url": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"}}},
            "statistics": stats}


def google_error(status, reason, message="error"):
    return status, {"error": {"code": status, "message": message, "errors": [{"reason": reason}],
                              "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}]}}


def youtube(routes) -> tuple[YouTube, Recorder]:
    rec = Recorder(routes)
    return YouTube(KEY, client=rec.client()), rec


def test_requires_api_key():
    with pytest.raises(MissingApiKeyError):
        YouTube("")


def test_handle_is_resolved_without_spending_a_search():
    yt, rec = youtube({"/youtube/v3/channels": (200, {"items": [channel(MRBEAST, "MrBeast")]})})
    [profile] = yt.channels.search("https://www.youtube.com/@MrBeast")
    assert rec.paths() == ["/youtube/v3/channels"]  # 1 unidad de cuota, no 100
    assert rec.requests[0].url.params["forHandle"] == "@MrBeast"
    assert profile.id == profile.ref == MRBEAST
    assert profile.subtitle == "@mrbeast"
    assert profile.url == "https://www.youtube.com/@mrbeast"
    assert profile.avatar.endswith("=s240")
    assert profile.headline == 519_000_000  # texto convertido a entero


def test_free_text_search_keeps_the_search_order():
    def channels(request):
        # La API devuelve los canales en otro orden que el pedido
        return httpx.Response(200, json={"items": [channel(GAMING, "MrBeast Gaming"), channel(MRBEAST, "MrBeast")]})

    yt, rec = youtube({
        "/youtube/v3/search": (200, {"items": [{"id": {"kind": "youtube#channel", "channelId": MRBEAST}},
                                               {"id": {"kind": "youtube#channel", "channelId": GAMING}}]}),
        "/youtube/v3/channels": channels,
    })
    profiles = yt.channels.search("mr beast")
    assert [p.name for p in profiles] == ["MrBeast", "MrBeast Gaming"]
    assert rec.requests[0].url.params["type"] == "channel"
    assert rec.requests[1].url.params["id"] == f"{MRBEAST},{GAMING}"


def test_unknown_handle_falls_back_to_search():
    yt, rec = youtube({
        "/youtube/v3/channels": lambda r: httpx.Response(
            200, json={"items": [] if "forHandle" in r.url.params else [channel(MRBEAST, "MrBeast")]}),
        "/youtube/v3/search": (200, {"items": [{"id": {"channelId": MRBEAST}}]}),
    })
    assert [p.id for p in yt.channels.search("@mrbeast6000")] == [MRBEAST]
    assert rec.requests[1].url.params["q"] == "mrbeast6000"


def test_channel_snapshot_flags_rounded_subscribers():
    yt, _ = youtube({"/youtube/v3/channels": (200, {"items": [channel(MRBEAST, "MrBeast")]})})
    snap = yt.channels.snapshot(MRBEAST)
    assert snap.main == "subscribers"
    assert snap.counts == {"subscribers": 519_000_000, "views": 140_706_858_532, "videos": 1003}
    assert snap.rounded == ("subscribers",)


def test_hidden_subscribers_make_views_the_main_count():
    yt, _ = youtube({"/youtube/v3/channels": (200, {"items": [channel(MRBEAST, "MrBeast", hidden=True)]})})
    snap = yt.channels.snapshot(MRBEAST)
    assert "subscribers" not in snap.counts
    assert snap.main == "views"
    assert snap.rounded == ()


def test_video_link_skips_search_and_hidden_likes_are_omitted():
    yt, rec = youtube({"/youtube/v3/videos": (200, {"items": [video("kJQP7kiw5Fk", likes=None)]})})
    [profile] = yt.videos.search("https://youtu.be/kJQP7kiw5Fk")
    assert rec.paths() == ["/youtube/v3/videos"]
    assert profile.subtitle == "LuisFonsiVEVO"
    snap = yt.videos.snapshot("kJQP7kiw5Fk")
    assert snap.counts == {"views": 9_128_583_063, "comments": 4_395_127}


def test_video_id_that_does_not_exist_is_searched_as_text():
    yt, rec = youtube({
        "/youtube/v3/videos": lambda r: httpx.Response(
            200, json={"items": [video("abcdefghijk")] if r.url.params["id"] == "abcdefghijk" else []}),
        "/youtube/v3/search": (200, {"items": [{"id": {"videoId": "abcdefghijk"}}]}),
    })
    assert [p.id for p in yt.videos.search("minecraft20")] == ["abcdefghijk"]
    assert rec.paths() == ["/youtube/v3/videos", "/youtube/v3/search", "/youtube/v3/videos"]


def test_quota_error():
    yt, _ = youtube({"/youtube/v3/channels": google_error(403, "quotaExceeded")})
    with pytest.raises(QuotaExceededError):
        yt.channels.snapshot(MRBEAST)


def test_invalid_key_error_does_not_leak_the_key():
    # Respuesta real de Google ante una key inválida (400 con motivo API_KEY_INVALID en details)
    yt, _ = youtube({"/youtube/v3/channels": (400, {"error": {
        "code": 400, "message": "API key not valid. Please pass a valid API key.",
        "errors": [{"message": "API key not valid. Please pass a valid API key.", "domain": "global",
                    "reason": "badRequest"}],
        "status": "INVALID_ARGUMENT",
        "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}]}})})
    with pytest.raises(ApiKeyError) as err:
        yt.channels.search("@MrBeast")
    assert KEY not in str(err.value)


def test_missing_channel():
    yt, _ = youtube({"/youtube/v3/channels": (200, {"kind": "youtube#channelListResponse"})})
    with pytest.raises(NotFoundError):
        yt.channels.resolve("UC0000000000000000000000")


def test_unexpected_payload_is_an_upstream_error():
    yt, _ = youtube({"/youtube/v3/videos": (200, b"<html>mantenimiento</html>")})
    with pytest.raises(UpstreamError):
        yt.videos.snapshot("kJQP7kiw5Fk")
