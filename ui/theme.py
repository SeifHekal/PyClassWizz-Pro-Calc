"""Central iOS-inspired design tokens for PyClassWiz Pro.

Python code (matplotlib plots, QPainter widgets, LaTeX rendering) reads colours from
here so that both themes stay consistent with ``styles.qss``.
"""

from __future__ import annotations

from typing import Any

IOS: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#000000", "bg2": "#1C1C1E", "bg3": "#2C2C2E", "bg4": "#3A3A3C",
        "separator": "#38383A", "label": "#FFFFFF", "label2": "#98989F", "label3": "#636366",
        "blue": "#0A84FF", "orange": "#FF9F0A", "green": "#30D158", "red": "#FF453A",
        "teal": "#64D2FF", "yellow": "#FFD60A", "purple": "#BF5AF2", "pink": "#FF375F",
        "key_num": "#333333", "key_func": "#2C2C2E", "key_clear": "#A5A5A5", "key_clear_fg": "#000000",
    },
    "light": {
        "bg": "#F2F2F7", "bg2": "#FFFFFF", "bg3": "#E5E5EA", "bg4": "#D1D1D6",
        "separator": "#C6C6C8", "label": "#000000", "label2": "#6C6C70", "label3": "#AEAEB2",
        "blue": "#007AFF", "orange": "#FF9500", "green": "#34C759", "red": "#FF3B30",
        "teal": "#32ADE6", "yellow": "#FFCC00", "purple": "#AF52DE", "pink": "#FF2D55",
        "key_num": "#FFFFFF", "key_func": "#E5E5EA", "key_clear": "#D4D4D2", "key_clear_fg": "#000000",
    },
}

SERIES: tuple[str, ...] = ("#0A84FF", "#30D158", "#FF9F0A", "#FF453A", "#BF5AF2", "#64D2FF")

UI_FONT_FAMILIES: list[str] = ["Segoe UI", "Segoe UI Variable Display", "Inter", "SF Pro Display", "Noto Sans Arabic"]
MONO_FONT_FAMILIES: list[str] = ["Consolas", "JetBrains Mono", "Cascadia Code", "SF Mono"]

_THEME_PROPERTY = "pcw_theme"


def colors(theme: str) -> dict[str, str]:
    return IOS["light"] if theme == "light" else IOS["dark"]


def current_theme() -> str:
    """Theme stored on the QApplication by the main window (falls back to dark)."""
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            val = app.property(_THEME_PROPERTY)
            if val in ("light", "dark"):
                return str(val)
    except Exception:
        pass
    return "dark"


def set_current_theme(theme: str) -> None:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.setProperty(_THEME_PROPERTY, "light" if theme == "light" else "dark")


def mpl_colors(theme: str) -> dict[str, str]:
    c = colors(theme)
    return {
        "bg": c["bg2"], "axes_bg": c["bg2"], "fg": c["label"], "fg2": c["label2"],
        "grid": c["separator"], "axis": c["label3"],
        "blue": c["blue"], "green": c["green"], "orange": c["orange"], "red": c["red"],
        "teal": c["teal"], "purple": c["purple"], "yellow": c["yellow"],
    }


def style_axes(fig: Any, ax: Any, theme: str, grid: bool = True) -> dict[str, str]:
    """Apply a clean iOS-like look to a matplotlib figure/axes and return the colours used."""
    m = mpl_colors(theme)
    fig.patch.set_facecolor(m["bg"])
    ax.set_facecolor(m["axes_bg"])
    ax.tick_params(colors=m["fg2"], labelsize=8.5, length=0, pad=6)
    ax.xaxis.label.set_color(m["fg"])
    ax.yaxis.label.set_color(m["fg"])
    ax.title.set_color(m["fg"])
    for name, spine in ax.spines.items():
        if name in ("top", "right"):
            spine.set_visible(False)
        else:
            spine.set_color(m["grid"])
    if grid:
        ax.grid(True, linestyle="-", linewidth=0.6, alpha=0.6, color=m["grid"])
    return m


def style_legend(ax: Any, theme: str, **kwargs: Any) -> None:
    m = mpl_colors(theme)
    leg = ax.legend(frameon=True, facecolor=m["bg"], edgecolor=m["grid"], labelcolor=m["fg"], **kwargs)
    if leg is not None:
        leg.get_frame().set_alpha(0.92)


def repolish(widget: Any) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
