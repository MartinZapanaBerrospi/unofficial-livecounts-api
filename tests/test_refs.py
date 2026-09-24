import pytest

from unofficial_livecounts_api import InvalidInputError
from unofficial_livecounts_api.refs import Ref, tiktok_user, youtube_channel, youtube_video

MRBEAST = "UCX6OQ3DkcsbYNE6H8uQQuVA"


@pytest.mark.parametrize("text, expected", [
    (MRBEAST, Ref("id", MRBEAST)),
    (f"https://www.youtube.com/channel/{MRBEAST}", Ref("id", MRBEAST)),
    (f"youtube.com/channel/{MRBEAST}/videos", Ref("id", MRBEAST)),
    ("@MrBeast", Ref("handle", "@MrBeast")),
    ("https://m.youtube.com/@MrBeast/shorts", Ref("handle", "@MrBeast")),
    ("https://www.youtube.com/user/PewDiePie", Ref("username", "PewDiePie")),
    ("https://www.youtube.com/c/Vsauce", Ref("query", "Vsauce")),
    ("  mr beast  ", Ref("query", "mr beast")),
])
def test_youtube_channel(text, expected):
    assert youtube_channel(text) == expected


def test_youtube_channel_rejects_video_links():
    with pytest.raises(InvalidInputError):
        youtube_channel("https://www.youtube.com/watch?v=kJQP7kiw5Fk")


@pytest.mark.parametrize("text, expected", [
    ("https://www.youtube.com/watch?v=kJQP7kiw5Fk&t=42s", Ref("id", "kJQP7kiw5Fk")),
    ("https://youtu.be/kJQP7kiw5Fk?si=abc", Ref("id", "kJQP7kiw5Fk")),
    ("youtube.com/shorts/aqz-KE-bpKQ", Ref("id", "aqz-KE-bpKQ")),
    ("https://www.youtube.com/live/aqz-KE-bpKQ", Ref("id", "aqz-KE-bpKQ")),
    ("kJQP7kiw5Fk", Ref("id", "kJQP7kiw5Fk")),
    ("despacito", Ref("query", "despacito")),
])
def test_youtube_video(text, expected):
    assert youtube_video(text) == expected


def test_youtube_video_rejects_channel_links():
    with pytest.raises(InvalidInputError):
        youtube_video("https://www.youtube.com/@MrBeast")


@pytest.mark.parametrize("text, expected", [
    ("@khaby.lame", Ref("handle", "khaby.lame")),
    ("https://www.tiktok.com/@khaby.lame?lang=es", Ref("handle", "khaby.lame")),
    ("tiktok.com/@khaby.lame/video/7106594312292453675", Ref("handle", "khaby.lame")),
    ("khaby lame", Ref("query", "khaby lame")),
])
def test_tiktok_user(text, expected):
    assert tiktok_user(text) == expected


def test_tiktok_short_links_are_explained():
    with pytest.raises(InvalidInputError, match="enlace completo"):
        tiktok_user("https://vm.tiktok.com/ZMabc123/")
