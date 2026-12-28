# Contador en vivo de YouTube y TikTok

[![CI](https://github.com/MartinZapanaBerrospi/unofficial-livecounts-api/actions/workflows/ci.yml/badge.svg)](https://github.com/MartinZapanaBerrospi/unofficial-livecounts-api/actions/workflows/ci.yml)
[![App en Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://unofficial-livecounts-api.streamlit.app)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](unofficial_livecounts_api/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Librería en Python y tablero en Streamlit para seguir en vivo los suscriptores, vistas y seguidores de
canales, videos y cuentas de **YouTube** y **TikTok**. Busca por nombre, @usuario o enlace; el
contador se actualiza solo, mide el ritmo de crecimiento durante la visita y permite descargar las
lecturas en CSV.

**[unofficial-livecounts-api.streamlit.app](https://unofficial-livecounts-api.streamlit.app)**

![Contador en vivo de una cuenta de TikTok](docs/img/02_en_vivo.png)

## Fuentes de datos

| Plataforma | Fuente | Acceso |
|---|---|---|
| YouTube | [YouTube Data API v3](https://developers.google.com/youtube/v3), la API oficial | API key gratuita de Google Cloud |
| TikTok | Endpoint público de TokCounter, el que usa el contador de TikTok de Livecounts.io | Sin key; no oficial |

El nombre del repositorio viene de la librería original (ver [Créditos](#créditos)), que leía todo
desde Livecounts.io.

## Qué cambió en la versión 2

La versión anterior tenía errores que se veían en producción y otros que no. Esta versión reescribe
la librería y el tablero:

| Problema en la v1 | Cómo se resolvió |
|---|---|
| Para YouTube imitaba las cabeceras firmadas del sitio de Livecounts.io. Sin ellas, esa API responde *"Unauthorized… (Not free)"*: no es de uso público | YouTube se lee de la API oficial |
| TikTok nunca cargaba: el tablero pedía las cifras con el @usuario y la fuente solo acepta el ID numérico (HTTP 500) | `Profile.id` es siempre el ID que piden las estadísticas; una prueba cubre el caso |
| Las métricas se mostraban como código HTML sin interpretar | Métricas nativas de Streamlit |
| Verificación TLS desactivada (`verify=False`) | Activada |
| Nombres de la fuente insertados en HTML sin escapar | Todo texto externo se escapa; hay una prueba con un nombre malicioso |
| La página entera se recargaba cada 2 s con `sleep`, sin límite | Solo se actualiza el panel del contador (`st.fragment`), cada 15 s en TikTok y 30 s en YouTube, con caché compartida entre visitantes y pausa tras 30 min |
| `except: pass` y errores genéricos | Errores tipados con mensajes en español: cuota agotada, key inválida, cuenta inexistente, fuente caída |
| El README prometía modo asíncrono, Twitter y Twitch, que ya no existían | Documentación de lo que hay |
| Dependencias sin uso y ninguna prueba | 4 dependencias, 74 pruebas y CI |

## El tablero

![Búsqueda de canales, videos y cuentas](docs/img/01_inicio.png)

- **Búsqueda** por nombre, @usuario, enlace o ID. Los enlaces, @usuarios e IDs se resuelven sin pasar
  por el buscador de YouTube, que gasta 100 veces más cuota.
- **Contador en vivo** de la cifra principal, con el cambio desde que se abrió la página. Se pausa tras
  30 minutos (con un botón para seguir) para que una pestaña olvidada no consulte la fuente sin fin.
- **Próxima meta y ritmo**: cuánto falta para el siguiente número redondo y, al ritmo de la visita,
  cuándo llegaría.
- **Gráfico de la visita** de cualquier métrica, con eje ajustado para que se noten los cambios
  pequeños.
- **Datos de la visita** en tabla y en CSV.
- **Enlace para compartir**: la URL (`?p=tiktok_user&u=khaby.lame`) abre directamente el contador.

## La librería

```python
from unofficial_livecounts_api import TikTok, YouTube

tiktok = TikTok().users
cuenta = tiktok.search("@khaby.lame")[0]     # Profile: nombre, @usuario, avatar, id numérico
tiktok.snapshot(cuenta.id).counts
# {'followers': 162984180, 'likes': 2681413125, 'following': 80, 'videos': 1356}

youtube = YouTube(api_key="...")
canal = youtube.channels.search("https://www.youtube.com/@MrBeast")[0]
youtube.channels.snapshot(canal.id).counts   # {'subscribers': ..., 'views': ..., 'videos': ...}
youtube.videos.search("https://youtu.be/kJQP7kiw5Fk")
```

- `search(texto)` devuelve una lista de `Profile`; `resolve(ref)` recupera uno por su referencia
  estable; `snapshot(id)` lee sus cifras en ese instante (`Snapshot`).
- Las respuestas se validan con `msgspec`: si la fuente cambia de formato, el error lo dice en lugar
  de devolver ceros.
- Reintenta ante fallas de red y respuestas 502-504. Los errores nunca incluyen la API key.
- Errores: `NotFoundError`, `InvalidInputError`, `QuotaExceededError`, `ApiKeyError`,
  `MissingApiKeyError` y `UpstreamError`, todos subclases de `LivecountsError`.

### Cuota de YouTube

La API oficial da 10 000 unidades diarias gratis.

| Operación | Costo |
|---|---|
| Leer las cifras de un canal o video (cada actualización) | 1 unidad |
| Resolver un enlace, @usuario o ID | 1 unidad |
| Buscar por texto libre | 100 unidades |

El tablero guarda las búsquedas por 24 horas y comparte cada lectura entre quienes miran el mismo
canal, así que un canal seguido todo el día cuesta menos de 3 500 unidades.

## Cómo correrlo

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```

TikTok funciona sin configuración. Para YouTube:

1. En [Google Cloud Console](https://console.cloud.google.com/), crea un proyecto y habilita
   **YouTube Data API v3**.
2. En *Credenciales*, crea una **clave de API** y restríngela a YouTube Data API v3.
3. Guárdala en `.streamlit/secrets.toml` (ignorado por Git) o, en Streamlit Community Cloud, en
   *Settings → Secrets*:

   ```toml
   YOUTUBE_API_KEY = "tu-clave"
   ```

Pruebas (no usan la red: las fuentes se simulan con respuestas en el formato real):

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Estructura

```
├── dashboard.py                  # Entrada del tablero
├── app/
│   ├── views.py                  # Búsqueda y contador en vivo
│   ├── sources.py                # API key, clientes y caché compartida
│   ├── charts.py                 # Gráfico de la visita
│   └── format.py                 # Números y tiempos en español
├── unofficial_livecounts_api/
│   ├── youtube.py                # YouTube Data API v3
│   ├── tiktok.py                 # TokCounter
│   ├── refs.py                   # Enlaces, @usuarios, IDs o texto libre
│   ├── models.py                 # Profile y Snapshot
│   ├── http.py                   # Cliente HTTP con reintentos
│   └── errors.py
└── tests/                        # Librería, formato y tablero (AppTest)
```

## Límites

- **YouTube redondea los suscriptores a 3 cifras significativas** (519 M), así que en canales grandes
  ese contador avanza a saltos. Las vistas y los videos son exactos; el tablero lo advierte y no
  calcula ritmo sobre una cifra redondeada.
- **TokCounter no es una API oficial**: puede cambiar, limitar o bloquear las consultas sin aviso. Si
  responde con error, el tablero lo muestra y reintenta en la siguiente actualización.
- **El historial es de la visita**: no se guarda entre sesiones.

## Créditos

Basado en [unofficial-livecounts-api](https://github.com/jonaskahn/unofficial-livecounts-api), de
Jonas Kahn, bajo licencia MIT. La versión 2 reescribe la librería y agrega el tablero.
Licencia: [MIT](LICENSE).

## Autor de la versión 2

**Martín Zapana Berrospi** — Estudiante de Ingeniería de Sistemas y Bachiller en Ciencias con mención en Matemática, Universidad Nacional de Ingeniería (UNI).

[Portafolio](https://www.martinzapana.com) · [LinkedIn](https://www.linkedin.com/in/martin-eduardo-zapana-berrospi/) · [GitHub](https://github.com/MartinZapanaBerrospi)
