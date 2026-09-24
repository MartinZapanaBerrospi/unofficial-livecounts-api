"""Gráfico de la visita: una sola serie y un solo eje.

Los colores son los del tema oscuro de la app y también se leen sobre fondo claro.
"""

from datetime import datetime

import plotly.graph_objects as go

COLORS = {"series": "#3987e5", "grid": "#2c2c2a", "axis": "#383835", "muted": "#898781", "ink": "#c3c2b7",
          "surface": "#1a1a19"}


def session_chart(times: list[datetime], values: list[int], label: str) -> go.Figure:
    t = COLORS
    low, high = min(values), max(values)
    pad = max((high - low) * 0.2, 2)  # eje ajustado: en un contador en vivo importan los cambios pequeños
    fig = go.Figure(go.Scatter(
        x=times, y=values, mode="lines", line=dict(color=t["series"], width=2),
        hovertemplate=f"{label}: %{{y:,d}}<extra></extra>",
    ))
    # Marca en la última lectura: el valor que muestra el contador
    fig.add_trace(go.Scatter(
        x=[times[-1]], y=[values[-1]], mode="markers", hoverinfo="skip",
        marker=dict(size=9, color=t["series"], line=dict(width=2, color=t["surface"])),
    ))
    fig.update_layout(
        height=300, margin=dict(l=8, r=16, t=8, b=8), showlegend=False, separators=",.",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="system-ui, -apple-system, 'Segoe UI', sans-serif", color=t["ink"], size=12),
        hovermode="x unified", hoverlabel=dict(bgcolor=t["surface"], bordercolor=t["axis"], font_color=t["ink"]),
        xaxis=dict(tickformat="%H:%M:%S", hoverformat="%H:%M:%S", showgrid=False, linecolor=t["axis"],
                   tickfont_color=t["muted"], showspikes=True, spikecolor=t["muted"], spikethickness=1,
                   spikedash="solid", spikemode="across"),
        yaxis=dict(tickformat=",d", gridcolor=t["grid"], zeroline=False, range=[low - pad, high + pad],
                   tickfont_color=t["muted"], nticks=5),
    )
    return fig
