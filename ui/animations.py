"""Smooth, non-jittery Qt animation helpers for sidebar, drawers, banners, and mode transitions."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

_QWIDGETSIZE_MAX = 16777215


def animate_width_pair(
    widget: QWidget,
    start_w: int,
    end_w: int,
    duration: int = 220,
    *,
    hide_on_finish: bool = False,
) -> QParallelAnimationGroup:
    """Smoothly animate both minimumWidth and maximumWidth so layouts never fight."""
    prev = getattr(widget, "_pcw_width_anim", None)
    if prev is not None:
        prev.stop()

    group = QParallelAnimationGroup(widget)
    for prop in (b"minimumWidth", b"maximumWidth"):
        anim = QPropertyAnimation(widget, prop, group)
        anim.setDuration(duration)
        anim.setStartValue(start_w)
        anim.setEndValue(end_w)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        group.addAnimation(anim)

    if hide_on_finish:
        group.finished.connect(widget.hide)
    widget._pcw_width_anim = group  # type: ignore[attr-defined]
    group.start()
    return group


def fade_in_widget(widget: QWidget, duration: int = 140) -> QPropertyAnimation:
    """Fade in a widget and remove its QGraphicsOpacityEffect immediately upon completion."""
    prev = getattr(widget, "_pcw_fade_anim", None)
    if prev is not None:
        prev.stop()

    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)

    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _cleanup() -> None:
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)

    anim.finished.connect(_cleanup)
    widget._pcw_fade_anim = anim  # type: ignore[attr-defined]
    anim.start()
    return anim


def animate_banner_show(banner: QWidget, duration: int = 160) -> QPropertyAnimation:
    """Expand an inline banner smoothly from 0 height to its sizeHint height."""
    prev = getattr(banner, "_pcw_banner_anim", None)
    if prev is not None:
        prev.stop()

    banner.setMaximumHeight(_QWIDGETSIZE_MAX)
    banner.show()
    target_h = max(34, banner.sizeHint().height())
    banner.setMaximumHeight(0)

    anim = QPropertyAnimation(banner, b"maximumHeight", banner)
    anim.setDuration(duration)
    anim.setStartValue(0)
    anim.setEndValue(target_h)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.finished.connect(lambda: banner.setMaximumHeight(_QWIDGETSIZE_MAX))
    banner._pcw_banner_anim = anim  # type: ignore[attr-defined]
    anim.start()
    return anim


def animate_banner_hide(banner: QWidget, duration: int = 140) -> QPropertyAnimation | None:
    """Collapse an inline banner smoothly to 0 height, then hide it."""
    if not banner.isVisible():
        return None
    prev = getattr(banner, "_pcw_banner_anim", None)
    if prev is not None:
        prev.stop()

    start_h = max(0, banner.height())
    anim = QPropertyAnimation(banner, b"maximumHeight", banner)
    anim.setDuration(duration)
    anim.setStartValue(start_h)
    anim.setEndValue(0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _done() -> None:
        banner.hide()
        banner.setMaximumHeight(_QWIDGETSIZE_MAX)

    anim.finished.connect(_done)
    banner._pcw_banner_anim = anim  # type: ignore[attr-defined]
    anim.start()
    return anim
