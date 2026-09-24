"""TokCounter simulado con respuestas copiadas de la API real."""

import httpx
import pytest

from conftest import Recorder
from unofficial_livecounts_api import InvalidInputError, NotFoundError, TikTok, UpstreamError

SEARCH = {"cache": False, "success": True, "userData": [
    {"id": "khaby", "isInvalidID": False, "userId": "9736662", "username": "Khatherine", "avatar": "https://a/1.jpg"},
    {"id": "khaby.lame", "isInvalidID": False, "userId": "127905465618821121", "username": "Khabane lame",
     "avatar": "https://a/2.jpg"},
    {"id": "roto", "isInvalidID": True, "userId": "", "username": "", "avatar": None},
]}
STATS = {"cache": False, "success": True, "followerCount": 162984180, "likeCount": 2681413125,
         "followingCount": 80, "videoCount": 1356}


def tiktok(routes) -> tuple[TikTok, Recorder]:
    rec = Recorder(routes)
    return TikTok(client=rec.client()), rec


def test_search_keeps_the_numeric_id_for_stats():
    """Regresión: la versión anterior pedía las cifras con el @usuario y TokCounter respondía HTTP 500."""
    tt, _ = tiktok({"/user/search/": (200, SEARCH)})
    profiles = tt.users.search("khaby")
    assert [(p.ref, p.id) for p in profiles] == [("khaby", "9736662"), ("khaby.lame", "127905465618821121")]
    assert profiles[1].url == "https://www.tiktok.com/@khaby.lame"
    assert profiles[1].subtitle == "@khaby.lame"


def test_handle_search_puts_the_exact_account_first():
    tt, rec = tiktok({"/user/search/": (200, SEARCH)})
    assert tt.users.search("@khaby.lame")[0].ref == "khaby.lame"
    assert rec.paths() == ["/user/search/khaby.lame"]


def test_resolve_by_handle():
    tt, _ = tiktok({"/user/search/": (200, SEARCH)})
    assert tt.users.resolve("@Khaby.Lame").id == "127905465618821121"
    with pytest.raises(NotFoundError):
        tt.users.resolve("nadie.aqui")


def test_snapshot_maps_every_count():
    tt, rec = tiktok({"/user/stats/": (200, STATS)})
    snap = tt.users.snapshot("127905465618821121")
    assert rec.paths() == ["/user/stats/127905465618821121"]
    assert snap.main == "followers"
    assert snap.counts == {"followers": 162984180, "likes": 2681413125, "following": 80, "videos": 1356}


def test_snapshot_rejects_a_handle():
    tt, rec = tiktok({})
    with pytest.raises(InvalidInputError):
        tt.users.snapshot("khaby.lame")
    assert rec.requests == []


def test_invalid_id_is_not_found():
    tt, _ = tiktok({"/user/stats/": (500, {"success": False, "message": "Invalid ID"})})
    with pytest.raises(NotFoundError):
        tt.users.snapshot("123")


def test_failed_fetch_is_an_upstream_error():
    tt, _ = tiktok({"/user/stats/": (500, {"success": False, "message": "Failed to fetch data"})})
    with pytest.raises(UpstreamError, match="Failed to fetch data"):
        tt.users.snapshot("1")


def test_transient_errors_are_retried():
    answers = iter([httpx.Response(503, text="busy"), httpx.Response(200, json=STATS)])
    tt, rec = tiktok({"/user/stats/": lambda r: next(answers)})
    assert tt.users.snapshot("127905465618821121").counts["followers"] == 162984180
    assert len(rec.requests) == 2


def test_network_failure_after_retries():
    def down(request):
        raise httpx.ConnectTimeout("timeout", request=request)

    tt, rec = tiktok({"/user/stats/": down})
    with pytest.raises(UpstreamError, match="no respondió"):
        tt.users.snapshot("127905465618821121")
    assert len(rec.requests) == 3


def test_html_error_page_is_an_upstream_error():
    tt, _ = tiktok({"/user/search/": (403, b"<html>Cloudflare</html>")})
    with pytest.raises(UpstreamError):
        tt.users.search("khaby")

