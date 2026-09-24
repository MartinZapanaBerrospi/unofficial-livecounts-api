"""Cliente en Python para los contadores públicos de YouTube y TikTok.

YouTube usa la API oficial (YouTube Data API v3, con una API key gratuita). TikTok usa el endpoint
público de TokCounter, el mismo que muestra Livecounts.io.

    from unofficial_livecounts_api import TikTok, YouTube

    cuenta = TikTok().users.search("@khaby.lame")[0]
    TikTok().users.snapshot(cuenta.id).counts   # {"followers": ..., "likes": ..., ...}

    canal = YouTube(api_key).channels.search("@MrBeast")[0]
    YouTube(api_key).channels.snapshot(canal.id).counts
"""

from .errors import (
    ApiKeyError,
    InvalidInputError,
    LivecountsError,
    MissingApiKeyError,
    NotFoundError,
    QuotaExceededError,
    UpstreamError,
)
from .models import METRICS, Profile, Snapshot
from .tiktok import TikTok, TikTokUsers
from .youtube import YouTube, YouTubeChannels, YouTubeVideos

__version__ = "2.0.0"

__all__ = [
    "METRICS", "ApiKeyError", "InvalidInputError", "LivecountsError", "MissingApiKeyError", "NotFoundError",
    "Profile", "QuotaExceededError", "Snapshot", "TikTok", "TikTokUsers", "UpstreamError", "YouTube",
    "YouTubeChannels", "YouTubeVideos",
]
