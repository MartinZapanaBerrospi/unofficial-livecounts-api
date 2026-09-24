"""Números y tiempos en español: 1.234.567, 519 M, 3 min."""

import re

MARKDOWN_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~$:])")


def num(n: float) -> str:
    return f"{int(n):,}".replace(",", ".")


def signed(n: float) -> str:
    return f"+{num(n)}" if n > 0 else f"−{num(-n)}" if n < 0 else "0"


def compact(n: float) -> str:
    """Cifra corta para metas y resúmenes: 1,4 mil · 519 M · 140,7 mil M."""
    for size, suffix in ((1e9, "mil M"), (1e6, "M"), (1e3, "mil")):
        if abs(n) >= size:
            value = n / size
            text = f"{value:.0f}" if value >= 100 or value == int(value) else f"{value:.1f}".replace(".", ",")
            return f"{text} {suffix}"
    return num(n)


def next_goal(n: int) -> int:
    """El siguiente número redondo a dos cifras: 518.941.416 → 520.000.000; 1.356 → 1.400."""
    step = 10 ** max(len(str(max(n, 1))) - 2, 1)
    return (n // step + 1) * step


def duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    days = hours // 24
    if days < 730:
        return f"{num(days)} días"
    return f"{num(days // 365)} años"


def md(text: str) -> str:
    """Escapa un texto de la fuente para mostrarlo en Markdown sin que se interprete."""
    return MARKDOWN_SPECIAL.sub(r"\\\1", text)
