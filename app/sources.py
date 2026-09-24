"""Conexión del tablero con la librería: API key, clientes y caché compartida entre visitantes.

La caché hace que varias personas mirando el mismo canal compartan una sola consulta, y que una
búsqueda de YouTube (100 unidades de cuota) no se repita durante el día.
"""

import os

import msgspec
import streamlit as st

from unofficial_livecounts_api import Profile, Snapshot, TikTok, YouTube

KINDS = {
    "youtube_channel": {"label": "Canal de YouTube", "platform": "YouTube", "refresh": 30,
                        "placeholder": "@MrBeast, enlace del canal o nombre"},
    "youtube_video": {"label": "Video de YouTube", "platform": "YouTube", "refresh": 30,
                      "placeholder": "Enlace del video, ID o título"},
    "tiktok_user": {"label": "Cuenta de TikTok", "platform": "TikTok", "refresh": 15,
                    "placeholder": "@khaby.lame, enlace del perfil o nombre"},
}

LABELS = {"subscribers": "Suscriptores", "views": "Vistas", "videos": "Videos", "likes": "Me gusta",
          "comments": "Comentarios", "followers": "Seguidores", "following": "Siguiendo"}

SOURCE_NOTES = {
    "YouTube": "API oficial de YouTube (YouTube Data API v3)",
    "TikTok": "endpoint público de TokCounter, el que usa Livecounts.io",
}


def youtube_key() -> str | None:
    try:
        key = st.secrets.get("YOUTUBE_API_KEY")
    except FileNotFoundError:  # no hay archivo de secrets
        key = None
    return key or os.environ.get("YOUTUBE_API_KEY") or None


@st.cache_resource(show_spinner=False)
def _sources(api_key: str | None) -> dict:
    sources = {"tiktok_user": TikTok().users}
    if api_key:
        youtube = YouTube(api_key)
        sources |= {"youtube_channel": youtube.channels, "youtube_video": youtube.videos}
    return sources


def get_sources() -> dict:
    return _sources(youtube_key())


def available(kind: str) -> bool:
    return kind in get_sources()


# La caché guarda datos simples (dict) y no objetos: así no depende de la identidad de las clases
# cuando Streamlit recarga los módulos.
@st.cache_data(ttl=24 * 3600, max_entries=500, show_spinner=False)
def _search(kind: str, text: str) -> list[dict]:
    return msgspec.to_builtins(get_sources()[kind].search(text))


@st.cache_data(ttl=3600, max_entries=500, show_spinner=False)
def _resolve(kind: str, ref: str) -> dict:
    return msgspec.to_builtins(get_sources()[kind].resolve(ref))


@st.cache_data(ttl=25, max_entries=200, show_spinner=False)
def _youtube_snapshot(kind: str, profile_id: str) -> dict:
    return msgspec.to_builtins(get_sources()[kind].snapshot(profile_id))


@st.cache_data(ttl=12, max_entries=200, show_spinner=False)
def _tiktok_snapshot(kind: str, profile_id: str) -> dict:
    return msgspec.to_builtins(get_sources()[kind].snapshot(profile_id))


def search(kind: str, text: str) -> list[Profile]:
    return msgspec.convert(_search(kind, text), list[Profile])


def resolve(kind: str, ref: str) -> Profile:
    return msgspec.convert(_resolve(kind, ref), Profile)


def snapshot(kind: str, profile_id: str) -> Snapshot:
    cached = _tiktok_snapshot if kind == "tiktok_user" else _youtube_snapshot
    return msgspec.convert(cached(kind, profile_id), Snapshot)
