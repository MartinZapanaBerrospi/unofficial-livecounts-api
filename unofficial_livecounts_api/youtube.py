"""YouTube, con la API oficial (YouTube Data API v3).

Necesita una API key gratuita de Google Cloud. La cuota diaria es de 10 000 unidades:
channels.list y videos.list cuestan 1 unidad; search.list, 100. Por eso los enlaces, @usuarios
e IDs se resuelven sin pasar por el buscador.

Límite de la fuente: YouTube publica los suscriptores redondeados a 3 cifras significativas.
Las vistas y los videos son exactos.
"""

from datetime import datetime, timezone

import httpx
import msgspec

from . import refs
from .errors import (
    ApiKeyError,
    LivecountsError,
    MissingApiKeyError,
    NotFoundError,
    QuotaExceededError,
    UpstreamError,
)
from .http import get, make_client
from .models import Profile, Snapshot

API = "https://www.googleapis.com/youtube/v3"
QUOTA_REASONS = {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"}
KEY_REASONS = {"keyInvalid", "keyExpired", "accessNotConfigured", "ipRefererBlocked", "API_KEY_INVALID",
               "SERVICE_DISABLED", "API_KEY_SERVICE_BLOCKED"}


# --- Formato de las respuestas (solo los campos que se usan; los números llegan como texto) ---

class _Thumb(msgspec.Struct):
    url: str


class _Thumbs(msgspec.Struct):
    default: _Thumb | None = None
    medium: _Thumb | None = None
    high: _Thumb | None = None

    def best(self) -> str | None:
        thumb = self.medium or self.high or self.default
        return thumb.url if thumb else None


class _ChannelSnippet(msgspec.Struct):
    title: str
    customUrl: str | None = None
    thumbnails: _Thumbs = msgspec.field(default_factory=_Thumbs)


class _ChannelStats(msgspec.Struct):
    viewCount: int = 0
    videoCount: int = 0
    subscriberCount: int | None = None
    hiddenSubscriberCount: bool = False


class _Channel(msgspec.Struct):
    id: str
    snippet: _ChannelSnippet | None = None
    statistics: _ChannelStats = msgspec.field(default_factory=_ChannelStats)


class _VideoSnippet(msgspec.Struct):
    title: str
    channelTitle: str = ""
    thumbnails: _Thumbs = msgspec.field(default_factory=_Thumbs)


class _VideoStats(msgspec.Struct):
    viewCount: int = 0
    likeCount: int | None = None  # ausente si el video oculta los "me gusta"
    commentCount: int | None = None  # ausente si los comentarios están desactivados


class _Video(msgspec.Struct):
    id: str
    snippet: _VideoSnippet | None = None
    statistics: _VideoStats = msgspec.field(default_factory=_VideoStats)


class _SearchId(msgspec.Struct):
    channelId: str | None = None
    videoId: str | None = None


class _SearchItem(msgspec.Struct):
    id: _SearchId


class _Channels(msgspec.Struct):
    items: list[_Channel] = []


class _Videos(msgspec.Struct):
    items: list[_Video] = []


class _Search(msgspec.Struct):
    items: list[_SearchItem] = []


class _ErrorDetail(msgspec.Struct):
    reason: str = ""


class _ErrorBody(msgspec.Struct):
    message: str = ""
    errors: list[_ErrorDetail] = []
    details: list[_ErrorDetail] = []


class _ErrorResponse(msgspec.Struct):
    error: _ErrorBody = msgspec.field(default_factory=_ErrorBody)


def _error(response: httpx.Response) -> LivecountsError:
    try:
        body = msgspec.json.decode(response.content, type=_ErrorResponse).error
    except msgspec.DecodeError:
        body = _ErrorBody()
    reasons = {d.reason for d in body.errors + body.details}
    if reasons & QUOTA_REASONS:
        return QuotaExceededError("Se agotó la cuota diaria de la API de YouTube; se renueva a medianoche, "
                                  "hora del Pacífico.")
    if reasons & KEY_REASONS or "API key" in body.message:
        return ApiKeyError("La API key de YouTube no es válida o no tiene habilitada YouTube Data API v3.")
    if response.status_code == 404:
        return NotFoundError("YouTube no encontró ese recurso.")
    return UpstreamError(f"YouTube respondió {response.status_code}: {body.message or 'sin detalle'}")


def _in_order(items: list, ids: list[str]) -> list:
    """La API no respeta el orden de los IDs pedidos; se devuelve en el orden de la búsqueda."""
    by_id = {item.id: item for item in items}
    return [by_id[i] for i in ids if i in by_id]


class _YouTubeResource:
    kind = ""

    def __init__(self, api_key: str, client: httpx.Client):
        self._key = api_key
        self._client = client

    def _call(self, resource: str, type_: type, **params):
        response = get(self._client, f"{API}/{resource}", params={**params, "key": self._key})
        if response.status_code != 200:
            raise _error(response)
        try:
            return msgspec.json.decode(response.content, type=type_, strict=False)
        except msgspec.DecodeError as exc:
            raise UpstreamError(f"YouTube devolvió un formato inesperado: {exc}") from None

    def _search_ids(self, text: str, type_: str, limit: int) -> list[str]:
        found = self._call("search", _Search, part="snippet", type=type_, q=text, maxResults=limit)
        ids = [item.id.channelId if type_ == "channel" else item.id.videoId for item in found.items]
        return [i for i in ids if i]


class YouTubeChannels(_YouTubeResource):
    kind = "youtube_channel"

    def _lookup(self, **params) -> list[Profile]:
        found = self._call("channels", _Channels, part="snippet,statistics", **params).items
        if "id" in params:
            found = _in_order(found, params["id"].split(","))
        return [self._profile(c) for c in found if c.snippet]

    def _profile(self, channel: _Channel) -> Profile:
        s, stats = channel.snippet, channel.statistics
        handle = s.customUrl if s.customUrl and s.customUrl.startswith("@") else None
        return Profile(
            kind=self.kind, id=channel.id, ref=channel.id, name=s.title,
            url=f"https://www.youtube.com/{handle}" if handle else f"https://www.youtube.com/channel/{channel.id}",
            subtitle=handle, avatar=s.thumbnails.best(),
            headline=None if stats.hiddenSubscriberCount else stats.subscriberCount,
        )

    def search(self, text: str, limit: int = 8) -> list[Profile]:
        """Canales que coinciden con un enlace, @usuario, ID o texto libre."""
        ref = refs.youtube_channel(text)
        if ref.kind == "id":
            return self._lookup(id=ref.value)
        if ref.kind in {"handle", "username"}:
            found = self._lookup(**{"forHandle" if ref.kind == "handle" else "forUsername": ref.value})
            if found:
                return found
        ids = self._search_ids(ref.value.lstrip("@"), "channel", limit)
        return self._lookup(id=",".join(ids)) if ids else []

    def resolve(self, channel_id: str) -> Profile:
        found = self._lookup(id=channel_id)
        if not found:
            raise NotFoundError("No existe un canal de YouTube con ese ID.")
        return found[0]

    def snapshot(self, channel_id: str) -> Snapshot:
        items = self._call("channels", _Channels, part="statistics", id=channel_id).items
        if not items:
            raise NotFoundError("No existe un canal de YouTube con ese ID.")
        stats = items[0].statistics
        counts = {}
        if not stats.hiddenSubscriberCount and stats.subscriberCount is not None:
            counts["subscribers"] = stats.subscriberCount
        counts |= {"views": stats.viewCount, "videos": stats.videoCount}
        return Snapshot(kind=self.kind, id=channel_id, taken_at=datetime.now(timezone.utc), counts=counts,
                        rounded=("subscribers",) if "subscribers" in counts else ())


class YouTubeVideos(_YouTubeResource):
    kind = "youtube_video"

    def _lookup(self, ids: list[str]) -> list[Profile]:
        found = self._call("videos", _Videos, part="snippet,statistics", id=",".join(ids)).items
        return [self._profile(v) for v in _in_order(found, ids) if v.snippet]

    def _profile(self, video: _Video) -> Profile:
        s = video.snippet
        return Profile(
            kind=self.kind, id=video.id, ref=video.id, name=s.title,
            url=f"https://www.youtube.com/watch?v={video.id}", subtitle=s.channelTitle or None,
            avatar=s.thumbnails.best(), headline=video.statistics.viewCount,
        )

    def search(self, text: str, limit: int = 8) -> list[Profile]:
        """Videos que coinciden con un enlace, ID o texto libre."""
        ref = refs.youtube_video(text)
        if ref.kind == "id":
            found = self._lookup([ref.value])
            if found:
                return found
        ids = self._search_ids(text.strip(), "video", limit)
        return self._lookup(ids) if ids else []

    def resolve(self, video_id: str) -> Profile:
        found = self._lookup([video_id])
        if not found:
            raise NotFoundError("No existe un video público de YouTube con ese ID.")
        return found[0]

    def snapshot(self, video_id: str) -> Snapshot:
        items = self._call("videos", _Videos, part="statistics", id=video_id).items
        if not items:
            raise NotFoundError("No existe un video público de YouTube con ese ID.")
        stats = items[0].statistics
        counts = {"views": stats.viewCount}
        if stats.likeCount is not None:
            counts["likes"] = stats.likeCount
        if stats.commentCount is not None:
            counts["comments"] = stats.commentCount
        return Snapshot(kind=self.kind, id=video_id, taken_at=datetime.now(timezone.utc), counts=counts)


class YouTube:
    """Punto de entrada: `YouTube(api_key).channels` y `YouTube(api_key).videos`."""

    def __init__(self, api_key: str | None, client: httpx.Client | None = None):
        if not api_key:
            raise MissingApiKeyError("Falta la API key de YouTube Data API v3 (variable YOUTUBE_API_KEY).")
        client = client or make_client()
        self.channels = YouTubeChannels(api_key, client)
        self.videos = YouTubeVideos(api_key, client)
