"""Interpreta lo que escribe la persona: un enlace, un @usuario, un ID o texto libre.

Resolver enlaces, @usuarios e IDs sin pasar por el buscador ahorra cuota en YouTube: una búsqueda
cuesta 100 unidades y una consulta por ID o @usuario, 1.
"""

import re
from typing import NamedTuple
from urllib.parse import parse_qs, unquote, urlparse

from .errors import InvalidInputError

YOUTUBE_HOSTS = {"youtube.com", "youtu.be", "music.youtube.com"}
TIKTOK_HOSTS = {"tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}

CHANNEL_ID = re.compile(r"UC[\w-]{22}")
VIDEO_ID = re.compile(r"[\w-]{11}")
YOUTUBE_HANDLE = re.compile(r"@[\w.\-]{3,30}")
TIKTOK_HANDLE = re.compile(r"@[\w.]{2,24}")


class Ref(NamedTuple):
    kind: str  # "id", "handle", "username" o "query"
    value: str


def _as_url(text: str, hosts: set[str]) -> tuple[str, list[str], dict[str, list[str]]] | None:
    """Host, segmentos de la ruta y parámetros, si el texto es un enlace a uno de esos sitios."""
    if " " in text:
        return None
    parsed = urlparse(text if "://" in text else f"https://{text}")
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    if host not in hosts:
        return None
    segments = [unquote(s) for s in parsed.path.split("/") if s]
    return host, segments, parse_qs(parsed.query)


def youtube_channel(text: str) -> Ref:
    text = text.strip()
    url = _as_url(text, YOUTUBE_HOSTS)
    if url:
        _, seg, _ = url
        if len(seg) >= 2 and seg[0] == "channel" and CHANNEL_ID.fullmatch(seg[1]):
            return Ref("id", seg[1])
        if seg and YOUTUBE_HANDLE.fullmatch(seg[0]):
            return Ref("handle", seg[0])
        if len(seg) >= 2 and seg[0] == "user":
            return Ref("username", seg[1])
        if len(seg) >= 2 and seg[0] == "c":  # URL personalizada antigua: la API no la resuelve
            return Ref("query", seg[1])
        raise InvalidInputError("Ese enlace no es de un canal de YouTube.")
    if CHANNEL_ID.fullmatch(text):
        return Ref("id", text)
    if YOUTUBE_HANDLE.fullmatch(text):
        return Ref("handle", text)
    return Ref("query", text)


def youtube_video(text: str) -> Ref:
    text = text.strip()
    url = _as_url(text, YOUTUBE_HOSTS)
    if url:
        host, seg, query = url
        video_id = None
        if host == "youtu.be" and seg:
            video_id = seg[0]
        elif seg and seg[0] == "watch":
            video_id = query.get("v", [None])[0]
        elif len(seg) >= 2 and seg[0] in {"shorts", "live", "embed", "v"}:
            video_id = seg[1]
        if video_id and VIDEO_ID.fullmatch(video_id):
            return Ref("id", video_id)
        raise InvalidInputError("Ese enlace no es de un video de YouTube.")
    if VIDEO_ID.fullmatch(text):  # si no existe un video con ese ID, se busca como texto
        return Ref("id", text)
    return Ref("query", text)


def tiktok_user(text: str) -> Ref:
    text = text.strip()
    url = _as_url(text, TIKTOK_HOSTS)
    if url:
        host, seg, _ = url
        if host == "tiktok.com" and seg and TIKTOK_HANDLE.fullmatch(seg[0]):
            return Ref("handle", seg[0][1:])
        if host != "tiktok.com":
            raise InvalidInputError("Usa el enlace completo del perfil (tiktok.com/@usuario), no el enlace corto.")
        raise InvalidInputError("Ese enlace no es de un perfil de TikTok.")
    if TIKTOK_HANDLE.fullmatch(text):
        return Ref("handle", text[1:])
    return Ref("query", text)
