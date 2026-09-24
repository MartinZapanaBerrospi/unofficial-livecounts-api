"""Errores de la librería. Todos heredan de LivecountsError."""


class LivecountsError(Exception):
    """Base de todos los errores de la librería."""


class InvalidInputError(LivecountsError):
    """Lo escrito no corresponde al tipo de perfil pedido (por ejemplo, un enlace de video al buscar un canal)."""


class NotFoundError(LivecountsError):
    """El canal, video o cuenta no existe o no es público."""


class MissingApiKeyError(LivecountsError):
    """Falta la API key de YouTube Data API v3."""


class ApiKeyError(LivecountsError):
    """La API key no es válida o no tiene habilitada YouTube Data API v3."""


class QuotaExceededError(LivecountsError):
    """Se agotó la cuota diaria de la API de YouTube."""


class UpstreamError(LivecountsError):
    """La fuente no respondió o respondió algo inesperado."""
