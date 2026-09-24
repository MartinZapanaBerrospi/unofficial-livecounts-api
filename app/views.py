"""Pantallas del tablero: búsqueda y contador en vivo.

Todo texto que viene de la fuente (nombres, @usuarios, enlaces) se escapa antes de mostrarse.
"""

import csv
import html
import io
import time
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import streamlit as st

from unofficial_livecounts_api import (
    METRICS,
    ApiKeyError,
    InvalidInputError,
    LivecountsError,
    NotFoundError,
    Profile,
    QuotaExceededError,
    Snapshot,
)

from . import sources
from .charts import session_chart
from .format import compact, duration, md, next_goal, num, signed
from .sources import KINDS, LABELS, SOURCE_NOTES

MAX_POINTS = 720  # tope del historial de una visita
MAX_WATCH = 30 * 60  # segundos de actualización automática antes de pausar
REPO = "https://github.com/MartinZapanaBerrospi/unofficial-livecounts-api"
ORIGINAL = "https://github.com/jonaskahn/unofficial-livecounts-api"
PORTFOLIO = "https://www.martinzapana.com"
EXAMPLES = [
    ("MrBeast", "youtube_channel", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
    ("Despacito", "youtube_video", "kJQP7kiw5Fk"),
    ("Khaby Lame", "tiktok_user", "khaby.lame"),
]
# Enlaces de la versión anterior: ?u=youtube-live-subscriber-counter/UC...
OLD_SLUGS = {"youtube-live-subscriber-counter": "youtube_channel",
             "youtube-live-view-counter": "youtube_video",
             "tiktok-live-follower-counter": "tiktok_user"}
YOUTUBE_OFF = ("YouTube no está disponible en esta instancia: falta configurar la API key de YouTube Data API v3. "
               "TikTok sí funciona.")


def viewer_tz():
    try:
        return ZoneInfo(st.context.timezone) if st.context.timezone else timezone.utc
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc


def style() -> None:
    # Texto secundario con opacidad: se lee igual en el tema oscuro y en el claro
    st.markdown("""<style>
    .profile { display: flex; gap: 14px; align-items: center; margin: 4px 0 8px; }
    .profile img.avatar { width: 64px; height: 64px; border-radius: 50%; object-fit: cover; }
    .profile img.thumb { width: 112px; height: 63px; border-radius: 8px; object-fit: cover; }
    .profile-name { font-size: 1.35rem; font-weight: 700; line-height: 1.2; }
    .profile-sub { opacity: 0.72; font-size: 0.9rem; }
    .result-img img.avatar { width: 48px; height: 48px; border-radius: 50%; object-fit: cover; }
    .result-img img.thumb { width: 86px; height: 48px; border-radius: 6px; object-fit: cover; }
    .hero { margin: 12px 0 18px; }
    .hero-label { opacity: 0.72; font-size: 0.95rem; font-weight: 600; }
    .hero-num { font-size: clamp(2.6rem, 11vw, 4.75rem); font-weight: 700; line-height: 1.05;
                 letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }
    .hero-delta { opacity: 0.8; font-size: 0.95rem; margin-top: 4px; }
    .hero-delta.up { color: #0ca30c; opacity: 1; }
    [data-testid="stMetricValue"] { font-size: 1.5rem; font-variant-numeric: tabular-nums; }
    </style>""", unsafe_allow_html=True)


def route(params) -> tuple[str | None, str | None]:
    kind, ref = params.get("p"), params.get("u")
    if ref and not kind and "/" in ref:
        slug, _, ref = ref.partition("/")
        kind = OLD_SLUGS.get(slug)
    return (kind, ref) if kind in KINDS and ref else (None, None)


def open_profile(kind: str, ref: str, profile: Profile | None = None) -> None:
    st.query_params.from_dict({"p": kind, "u": ref})
    st.session_state["profile"] = profile


def go_home() -> None:
    st.query_params.clear()
    st.session_state.pop("profile", None)


def show_error(exc: LivecountsError) -> None:
    if isinstance(exc, (NotFoundError, InvalidInputError)):
        st.warning(str(exc), icon=":material/search_off:")
    elif isinstance(exc, (QuotaExceededError, ApiKeyError)):
        st.error(str(exc), icon=":material/key_off:")
    else:
        st.error(f"{exc} Intenta de nuevo en unos segundos.", icon=":material/cloud_off:")


def image_html(profile: Profile, css: str) -> str:
    if not profile.avatar:
        return ""
    shape = "thumb" if profile.kind == "youtube_video" else "avatar"
    return f'<div class="{css}"><img class="{shape}" src="{html.escape(profile.avatar)}" alt=""></div>'


# ─────────────────────────────── Búsqueda ───────────────────────────────

def search_view() -> None:
    st.title("Contador en vivo")
    st.markdown("Suscriptores, vistas y seguidores de **YouTube** y **TikTok**, actualizados solos mientras "
                "miras la página.")
    default = "youtube_channel" if sources.available("youtube_channel") else "tiktok_user"
    kind = st.radio("Qué quieres seguir", list(KINDS), index=list(KINDS).index(default), horizontal=True,
                    format_func=lambda k: KINDS[k]["label"], key="kind", label_visibility="collapsed")
    enabled = sources.available(kind)
    if not enabled:
        st.info(YOUTUBE_OFF, icon=":material/key_off:")

    with st.form("buscar", border=False, enter_to_submit=True):
        left, right = st.columns([4, 1], vertical_alignment="bottom")
        text = left.text_input("Buscar", placeholder=KINDS[kind]["placeholder"], label_visibility="collapsed")
        submitted = right.form_submit_button("Buscar", type="primary", icon=":material/search:", width="stretch",
                                             disabled=not enabled)
    if submitted and text.strip():
        st.session_state.pop("results", None)
        try:
            with st.spinner("Buscando…"):
                st.session_state["results"] = (kind, sources.search(kind, text.strip()))
        except LivecountsError as exc:
            show_error(exc)

    results = st.session_state.get("results")
    if results and results[0] == kind:
        render_results(*results)
    else:
        examples()


def render_results(kind: str, profiles: list[Profile]) -> None:
    if not profiles:
        st.caption("Sin resultados. Prueba con el @usuario o pega el enlace.")
        return
    headline = LABELS[METRICS[kind][0]].lower()
    for i, p in enumerate(profiles):
        with st.container(border=True):
            img, text, action = st.columns([0.9, 5, 2], vertical_alignment="center")
            img.markdown(image_html(p, "result-img"), unsafe_allow_html=True)
            details = [md(p.subtitle)] if p.subtitle else []
            if p.headline is not None:
                details.append(f"{compact(p.headline)} {headline}")
            text.markdown(f"**{md(p.name)}**  \n" + " · ".join(details))
            action.button("Ver en vivo", key=f"ver-{i}", on_click=open_profile, args=(kind, p.ref, p),
                          width="stretch")


def examples() -> None:
    st.caption("O prueba con uno de estos:")
    for col, (name, kind, ref) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        ok = sources.available(kind)
        col.button(f"{name} · {KINDS[kind]['platform']}", key=f"ej-{ref}", on_click=open_profile, args=(kind, ref),
                   disabled=not ok, width="stretch", help=None if ok else "Necesita la API key de YouTube")


# ─────────────────────────────── En vivo ───────────────────────────────

def live_view(kind: str, ref: str) -> None:
    st.button("Buscar otro", icon=":material/arrow_back:", on_click=go_home, type="tertiary")
    if not sources.available(kind):
        st.info(YOUTUBE_OFF, icon=":material/key_off:")
        return
    profile = st.session_state.get("profile")
    if not (profile and profile.kind == kind and profile.ref == ref):
        try:
            with st.spinner("Cargando…"):
                profile = sources.resolve(kind, ref)
        except LivecountsError as exc:
            show_error(exc)
            return
        st.session_state["profile"] = profile

    meta = KINDS[kind]
    name = html.escape(profile.name.replace("\n", " "))
    sub = " · ".join(html.escape(x) for x in (meta["label"], profile.subtitle) if x)
    st.markdown(f'<div class="profile">{image_html(profile, "")}<div><div class="profile-name">{name}</div>'
                f'<div class="profile-sub">{sub}</div></div></div>', unsafe_allow_html=True)
    st.link_button(f"Abrir en {meta['platform']}", profile.url, icon=":material/open_in_new:")

    live_panel(profile)
    st.caption(f"Fuente: {SOURCE_NOTES[meta['platform']]}. Se actualiza cada {meta['refresh']} s durante "
               f"{MAX_WATCH // 60} min; el historial y el gráfico son solo de esta visita.")


def resume(key: str) -> None:
    st.session_state["watch_started"][key] = time.time()


def live_panel(profile: Profile) -> None:
    interval = KINDS[profile.kind]["refresh"]
    key = f"{profile.kind}:{profile.id}"

    @st.fragment(run_every=interval)
    def panel() -> None:
        history = st.session_state.setdefault("history", {}).setdefault(key, [])
        started = st.session_state.setdefault("watch_started", {}).setdefault(key, time.time())
        snap = None
        # Una pestaña olvidada no debe consultar la fuente para siempre
        if time.time() - started > MAX_WATCH:
            st.info(f"La actualización se pausó tras {MAX_WATCH // 60} min para no saturar la fuente.",
                    icon=":material/pause_circle:")
            st.button(f"Seguir {MAX_WATCH // 60} min más", icon=":material/play_arrow:", on_click=resume,
                      args=(key,))
        else:
            try:
                snap = sources.snapshot(profile.kind, profile.id)
            except QuotaExceededError as exc:
                st.error(str(exc), icon=":material/hourglass_disabled:")
            except LivecountsError as exc:
                st.warning(f"No se pudo actualizar: {exc} Se reintenta en {interval} s.",
                           icon=":material/sync_problem:")
        # Varias personas pueden compartir la misma lectura en caché: no se duplica el punto
        if snap and (not history or history[-1].taken_at != snap.taken_at):
            history.append(snap)
            del history[:-MAX_POINTS]
        if history:
            render_counts(profile, history, interval)

    panel()


def render_counts(profile: Profile, history: list[Snapshot], interval: int) -> None:
    first, last = history[0], history[-1]
    main = last.main
    value = last.counts[main]
    change = value - first.counts.get(main, value)
    elapsed = (last.taken_at - first.taken_at).total_seconds()

    if len(history) == 1:
        delta, trend = f"Primera lectura; la siguiente en {interval} s", ""
    else:
        arrow = "▲ " if change > 0 else "▼ " if change < 0 else ""
        delta, trend = f"{arrow}{signed(change)} en {duration(elapsed)}", "up" if change > 0 else ""
    st.markdown(f'<div class="hero"><div class="hero-label">{LABELS[main]}</div>'
                f'<div class="hero-num">{num(value)}</div><div class="hero-delta {trend}">{delta}</div></div>',
                unsafe_allow_html=True)

    others = [m for m in last.counts if m != main]
    for col, metric in zip(st.columns(len(others)), others):
        d = last.counts[metric] - first.counts.get(metric, last.counts[metric])
        col.metric(LABELS[metric], num(last.counts[metric]), delta=signed(d) if d else None, border=True)

    st.markdown(pace_text(main, value, change, elapsed, last.rounded))
    chart(profile, history, interval)


def pace_text(main: str, value: int, change: int, elapsed: float, rounded: tuple[str, ...]) -> str:
    goal = next_goal(value)
    text = f"**Próxima meta: {compact(goal)}.** Faltan {num(goal - value)}."
    if main in rounded:
        return (text + " YouTube publica los suscriptores redondeados a 3 cifras, así que esta cifra avanza a "
                "saltos y no permite medir el ritmo. Las vistas sí son exactas.")
    if elapsed < 60:
        return text + " El ritmo aparece después del primer minuto."
    if change == 0:
        return text + f" Sin avance en los últimos {duration(elapsed)}."
    if change < 0:
        return text + f" Bajó {num(-change)} en {duration(elapsed)}."
    per_second = change / elapsed
    per_minute = per_second * 60
    if per_minute >= 10:
        rhythm = f"+{num(round(per_minute))} por minuto"
    elif per_minute >= 1:
        rhythm = f"+{per_minute:.1f} por minuto".replace(".", ",")
    else:
        rhythm = f"+{num(round(per_minute * 60))} por hora"
    return (text + f" Ritmo de esta visita: **{rhythm}**; si se mantuviera, la meta llegaría en unos "
            f"{duration((goal - value) / per_second)}.")


def chart(profile: Profile, history: list[Snapshot], interval: int) -> None:
    metrics = list(history[-1].counts)
    chosen = st.radio("Métrica del gráfico", metrics, format_func=LABELS.get, horizontal=True,
                      key=f"metrica-{profile.kind}-{profile.id}", label_visibility="collapsed")
    points = [(s.taken_at, s.counts[chosen]) for s in history if chosen in s.counts]
    st.markdown(f"**{LABELS[chosen]} en esta visita**")
    if len(points) < 2:
        st.caption(f"El gráfico aparece con la segunda lectura, en {interval} s.")
        return
    tz = viewer_tz()
    fig = session_chart([t.astimezone(tz) for t, _ in points], [v for _, v in points], LABELS[chosen])
    st.plotly_chart(fig, config={"displayModeBar": False})

    with st.expander("Datos de esta visita"):
        rows = [{"Hora": s.taken_at.astimezone(tz).strftime("%H:%M:%S"),
                 **{LABELS[k]: v for k, v in s.counts.items()}} for s in reversed(history)]
        st.dataframe(rows, hide_index=True, width="stretch", height=min(35 * (len(rows) + 1) + 3, 320))
        st.download_button("Descargar CSV", to_csv(history), file_name=f"{profile.ref}-{profile.kind}.csv",
                           mime="text/csv", icon=":material/download:", on_click="ignore")


def to_csv(history: list[Snapshot]) -> str:
    keys = list(dict.fromkeys(k for s in history for k in s.counts))
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["taken_at_utc", *keys])
    for s in history:
        writer.writerow([s.taken_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
                         *(s.counts.get(k, "") for k in keys)])
    return buffer.getvalue()


def footer() -> None:
    st.divider()
    st.caption(f"Hecho por [Martín Zapana]({PORTFOLIO}) · [Código en GitHub]({REPO}) · Basado en la librería "
               f"original de [Jonas Kahn]({ORIGINAL}) (MIT).")
