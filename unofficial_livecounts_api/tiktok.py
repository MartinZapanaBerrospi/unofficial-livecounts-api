"""TikTok, con el endpoint público de TokCounter (el que usa el contador de TikTok de Livecounts.io).

No pide API key ni cabeceras especiales. Es una fuente no oficial: puede cambiar sin aviso.

Ojo con los identificadores: la búsqueda devuelve el @usuario (`id`) y un ID numérico (`userId`);
las estadísticas solo aceptan el numérico.
"""

from datetime import datetime, timezone
from urllib.parse import quote

import httpx
import msgspec

from . import refs
from .errors import InvalidInputError, NotFoundError, UpstreamError
from .http import get, make_client
from .models import Profile, Snapshot

API = "https://tiktok-api.tokcounter.com"


class _User(msgspec.Struct):
    id: str  # @usuario, sin la arroba
    userId: str  # ID numérico
    username: str = ""  # nombre visible
    avatar: str | None = None
    isInvalidID: bool = False


class _Search(msgspec.Struct):
    success: bool = False
    message: str = ""
    userData: list[_User] = []


class _Stats(msgspec.Struct):
    success: bool = False
    message: str = ""
    followerCount: int = 0
    likeCount: int = 0
    followingCount: int = 0
    videoCount: int = 0


class TikTokUsers:
    kind = "tiktok_user"

    def __init__(self, client: httpx.Client):
        self._client = client

    def _call(self, path: str, type_: type):
        response = get(self._client, f"{API}/{path}")
        try:
            data = msgspec.json.decode(response.content, type=type_, strict=False)
        except msgspec.DecodeError:
            raise UpstreamError(f"TokCounter respondió {response.status_code} con un formato inesperado.") from None
        if response.status_code != 200 or not data.success:
            if data.message == "Invalid ID":
                raise NotFoundError("No existe una cuenta de TikTok con ese ID.")
            raise UpstreamError(f"TokCounter no pudo leer la cuenta ({data.message or response.status_code}).")
        return data

    def _profile(self, user: _User) -> Profile:
        return Profile(kind=self.kind, id=user.userId, ref=user.id, name=user.username or f"@{user.id}",
                       url=f"https://www.tiktok.com/@{user.id}", subtitle=f"@{user.id}", avatar=user.avatar)

    def search(self, text: str, limit: int = 8) -> list[Profile]:
        """Cuentas que coinciden con un enlace, @usuario o texto libre. Con @usuario, la exacta va primero."""
        ref = refs.tiktok_user(text)
        users = self._call(f"user/search/{quote(ref.value, safe='')}", _Search).userData
        profiles = [self._profile(u) for u in users if not u.isInvalidID and u.userId]
        if ref.kind == "handle":
            profiles.sort(key=lambda p: p.ref.lower() != ref.value.lower())
        return profiles[:limit]

    def resolve(self, handle: str) -> Profile:
        handle = handle.removeprefix("@")
        for profile in self.search(f"@{handle}"):
            if profile.ref.lower() == handle.lower():
                return profile
        raise NotFoundError(f"No existe una cuenta de TikTok @{handle}.")

    def snapshot(self, user_id: str) -> Snapshot:
        if not user_id.isdigit():
            raise InvalidInputError("TikTok pide el ID numérico de la cuenta (Profile.id), no el @usuario.")
        stats = self._call(f"user/stats/{user_id}", _Stats)
        counts = {"followers": stats.followerCount, "likes": stats.likeCount,
                  "following": stats.followingCount, "videos": stats.videoCount}
        return Snapshot(kind=self.kind, id=user_id, taken_at=datetime.now(timezone.utc), counts=counts)


class TikTok:
    """Punto de entrada: `TikTok().users`."""

    def __init__(self, client: httpx.Client | None = None):
        self.users = TikTokUsers(client or make_client())
