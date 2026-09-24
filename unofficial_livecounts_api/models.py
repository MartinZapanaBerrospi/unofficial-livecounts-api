"""Lo que devuelve la librería: perfiles (resultados de búsqueda) y lecturas de sus cifras."""

from datetime import datetime

import msgspec

# Métricas de cada tipo de perfil; la primera es la cifra principal del contador
METRICS: dict[str, tuple[str, ...]] = {
    "youtube_channel": ("subscribers", "views", "videos"),
    "youtube_video": ("views", "likes", "comments"),
    "tiktok_user": ("followers", "likes", "following", "videos"),
}


class Profile(msgspec.Struct, frozen=True):
    """Un canal, video o cuenta.

    `id` es lo que la fuente pide para leer las cifras; `ref` es una referencia estable y legible
    para volver a encontrarlo (en YouTube coincide con `id`; en TikTok es el @usuario).
    """

    kind: str
    id: str
    ref: str
    name: str
    url: str
    subtitle: str | None = None  # @usuario de la cuenta, o el canal que subió el video
    avatar: str | None = None
    headline: int | None = None  # cifra principal, cuando la búsqueda la trae


class Snapshot(msgspec.Struct, frozen=True):
    """Las cifras de un perfil en un instante."""

    kind: str
    id: str
    taken_at: datetime
    counts: dict[str, int]
    rounded: tuple[str, ...] = ()  # métricas que la fuente publica redondeadas

    @property
    def main(self) -> str:
        """La cifra principal disponible (un canal puede ocultar sus suscriptores)."""
        return next(m for m in METRICS[self.kind] if m in self.counts)
