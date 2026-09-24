"""El tablero con fuentes falsas: se prueba la interfaz sin depender de la red."""

from datetime import datetime, timedelta, timezone

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from app import sources, views
from unofficial_livecounts_api import NotFoundError, Profile, QuotaExceededError, Snapshot, UpstreamError

T0 = datetime(2026, 9, 23, 15, 0, tzinfo=timezone.utc)
KHABY = Profile(kind="tiktok_user", id="127905465618821121", ref="khaby.lame", name="Khabane lame",
                url="https://www.tiktok.com/@khaby.lame", subtitle="@khaby.lame", avatar="https://a/2.jpg")
MRBEAST = Profile(kind="youtube_channel", id="UCX6OQ3DkcsbYNE6H8uQQuVA", ref="UCX6OQ3DkcsbYNE6H8uQQuVA",
                  name="MrBeast", url="https://www.youtube.com/@mrbeast", subtitle="@mrbeast", headline=519_000_000)


class FakeSource:
    def __init__(self, profiles, counts, step=60, growth=None, rounded=(), error=None):
        self.profiles, self.counts, self.step = profiles, counts, step
        self.growth = growth or {}
        self.rounded, self.error = rounded, error
        self.reads = 0

    def search(self, text):
        return self.profiles

    def resolve(self, ref):
        if self.error and not isinstance(self.error, UpstreamError):
            raise self.error
        for p in self.profiles:
            if p.ref == ref:
                return p
        raise NotFoundError("No existe.")

    def snapshot(self, profile_id):
        if self.error:
            raise self.error
        n = self.reads
        self.reads += 1
        counts = {k: v + self.growth.get(k, 0) * n for k, v in self.counts.items()}
        return Snapshot(kind=self.profiles[0].kind, id=profile_id, taken_at=T0 + timedelta(seconds=self.step * n),
                        counts=counts, rounded=self.rounded)


@pytest.fixture
def install(monkeypatch):
    def _install(**fakes):
        monkeypatch.setattr(sources, "get_sources", lambda: fakes)
        monkeypatch.setattr(sources, "snapshot", lambda kind, pid: fakes[kind].snapshot(pid))  # sin caché
        return fakes

    st.cache_data.clear()
    yield _install
    st.cache_data.clear()


def tiktok_fake(**kw):
    counts = {"followers": 162_984_180, "likes": 2_681_413_125, "following": 80, "videos": 1356}
    return FakeSource([KHABY], counts, growth={"followers": 30}, **kw)


def app(**params) -> AppTest:
    at = AppTest.from_file("../dashboard.py", default_timeout=30)
    at.query_params.update(params)
    return at.run()


def markdown(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_home_without_youtube_key_offers_tiktok(install):
    install(tiktok_user=tiktok_fake())
    at = app()
    assert not at.exception
    assert at.radio[0].value == "tiktok_user"
    examples = {b.label: b.disabled for b in at.button if b.label.endswith(("YouTube", "TikTok"))}
    assert examples == {"MrBeast · YouTube": True, "Despacito · YouTube": True, "Khaby Lame · TikTok": False}


def test_youtube_tab_explains_the_missing_key(install):
    install(tiktok_user=tiktok_fake())
    at = app()
    at.radio[0].set_value("youtube_channel").run()
    assert "falta configurar la API key" in at.info[0].value


def test_search_then_follow_an_account(install):
    install(tiktok_user=tiktok_fake())
    at = app()
    at.text_input[0].input("khaby")
    next(b for b in at.button if b.label == "Buscar").click().run()
    assert "Khabane lame" in markdown(at)
    at.button(key="ver-0").click().run()
    assert not at.exception
    assert at.query_params["p"] == ["tiktok_user"] or at.query_params["p"] == "tiktok_user"
    assert "162.984.180" in markdown(at)
    assert "Primera lectura" in markdown(at)


def test_live_view_accumulates_readings_and_measures_the_pace(install):
    install(tiktok_user=tiktok_fake())
    at = app(p="tiktok_user", u="khaby.lame")
    at.run()  # segunda lectura, 60 s después
    text = markdown(at)
    assert "162.984.210" in text
    assert "▲ +30 en 1 min" in text
    assert "+30,0 por minuto" not in text and "+30 por minuto" in text
    assert at.get("plotly_chart")
    assert at.expander[0].label == "Datos de esta visita"
    assert [m.label for m in at.metric] == ["Me gusta", "Siguiendo", "Videos"]


def test_rounded_youtube_subscribers_are_explained(install):
    channel = FakeSource([MRBEAST], {"subscribers": 519_000_000, "views": 140_706_858_532, "videos": 1003},
                         rounded=("subscribers",))
    install(tiktok_user=tiktok_fake(), youtube_channel=channel)
    at = app(p="youtube_channel", u=MRBEAST.ref)
    assert not at.exception
    assert "519.000.000" in markdown(at)
    assert "redondeados a 3 cifras" in markdown(at)


def test_failed_reading_is_a_warning_not_a_crash(install):
    install(tiktok_user=tiktok_fake(error=UpstreamError("TokCounter no pudo leer la cuenta (Failed to fetch data).")))
    at = app(p="tiktok_user", u="khaby.lame")
    assert not at.exception
    assert "No se pudo actualizar" in at.warning[0].value


def test_quota_error_is_explained(install):
    channel = FakeSource([MRBEAST], {}, error=QuotaExceededError("Se agotó la cuota diaria de la API de YouTube."))
    install(tiktok_user=tiktok_fake(), youtube_channel=channel)
    at = app(p="youtube_channel", u=MRBEAST.ref)
    assert not at.exception
    assert "cuota" in at.error[0].value


def test_unknown_account_link(install):
    install(tiktok_user=tiktok_fake())
    at = app(p="tiktok_user", u="nadie.aqui")
    assert not at.exception
    assert "No existe" in at.warning[0].value


def test_names_from_the_source_are_escaped(install):
    evil = Profile(kind="tiktok_user", id="1", ref="evil", name='<img src=x onerror="alert(1)">',
                   url="https://www.tiktok.com/@evil", subtitle="@evil")
    install(tiktok_user=FakeSource([evil], {"followers": 1, "likes": 0, "following": 0, "videos": 0}))
    at = app(p="tiktok_user", u="evil")
    text = markdown(at)
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in text
    assert "<img src=x" not in text


def test_links_from_the_previous_version_still_work(install):
    install(tiktok_user=tiktok_fake())
    at = app(u="tiktok-live-follower-counter/khaby.lame")
    assert "Khabane lame" in markdown(at)


def test_csv_export():
    snaps = [Snapshot(kind="tiktok_user", id="1", taken_at=T0, counts={"followers": 10, "likes": 2}),
             Snapshot(kind="tiktok_user", id="1", taken_at=T0 + timedelta(seconds=10),
                      counts={"followers": 12, "likes": 2})]
    assert views.to_csv(snaps) == ("taken_at_utc,followers,likes\n2026-09-23T15:00:00+00:00,10,2\n"
                                   "2026-09-23T15:00:10+00:00,12,2\n")


def test_auto_refresh_pauses_after_30_minutes(install):
    fakes = install(tiktok_user=tiktok_fake())
    at = app(p="tiktok_user", u="khaby.lame")
    key = "tiktok_user:127905465618821121"
    at.session_state["watch_started"] = {key: 0.0}  # la visita empezó hace mucho
    at.run()
    reads = fakes["tiktok_user"].reads
    assert "se pausó tras 30 min" in at.info[0].value
    assert "162.984.180" in markdown(at)  # sigue mostrando la última lectura
    next(b for b in at.button if b.label == "Seguir 30 min más").click().run()
    assert fakes["tiktok_user"].reads == reads + 1
