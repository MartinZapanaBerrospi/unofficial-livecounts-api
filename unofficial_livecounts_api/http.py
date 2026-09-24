"""Cliente HTTP compartido: tiempo de espera, identificación y reintentos ante fallas transitorias."""

import time

import httpx

from .errors import UpstreamError

USER_AGENT = "unofficial-livecounts-api/2.0 (+https://github.com/MartinZapanaBerrospi/unofficial-livecounts-api)"
RETRY_STATUS = {502, 503, 504}
_sleep = time.sleep  # las pruebas lo reemplazan para no esperar


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=10.0, headers={"User-Agent": USER_AGENT}, transport=transport)


def get(client: httpx.Client, url: str, params: dict | None = None, retries: int = 2) -> httpx.Response:
    """GET que reintenta ante fallas de red y respuestas 502-504, con espera creciente.

    Los errores no incluyen la URL completa: en YouTube lleva la API key.
    """
    for attempt in range(retries + 1):
        try:
            response = client.get(url, params=params)
        except httpx.TransportError as exc:
            if attempt == retries:
                raise UpstreamError(f"{httpx.URL(url).host} no respondió ({type(exc).__name__})") from None
        else:
            if response.status_code not in RETRY_STATUS or attempt == retries:
                return response
        _sleep(0.5 * 2**attempt)
    raise AssertionError("inalcanzable")
