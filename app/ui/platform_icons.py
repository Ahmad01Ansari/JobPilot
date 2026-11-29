"""Centralized brand icon loader for job platforms."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap

from app.ui.sidebar_icons import render_vector_pixmap
from app.ui.theme import COLORS

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _ICON_DIR = Path(sys._MEIPASS) / "app" / "ui" / "assets" / "platform_icons"
else:
    _ICON_DIR = Path(__file__).resolve().parent / "assets" / "platform_icons"
_PIXMAP_CACHE: Dict[tuple[str, int], QPixmap] = {}


def get_platform_pixmap(platform_key: str, size: int = 18) -> QPixmap:
    """Return a crisp brand QPixmap for a platform, falling back to a vector icon."""
    key = (platform_key or "").strip().lower()
    cache_key = (key, size)
    if cache_key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[cache_key]

    icon_path = _ICON_DIR / f"{key}.png"
    if icon_path.is_file():
        pm = QPixmap(str(icon_path))
        if not pm.isNull():
            scaled = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            _PIXMAP_CACHE[cache_key] = scaled
            return scaled

    vector_map = {
        "universal": "terminal",
        "all": "compass",
        "workday": "shield",
    }
    vec_name = vector_map.get(key, "globe")
    color = COLORS.get("primary", "#58A6FF") if key != "all" else COLORS.get("accent", "#FF5F15")
    pm = render_vector_pixmap(vec_name, color, size)
    _PIXMAP_CACHE[cache_key] = pm
    return pm


def get_platform_icon(platform_key: str, size: int = 18) -> QIcon:
    """Return a QIcon for a platform using its local brand icon or vector fallback."""
    pm = get_platform_pixmap(platform_key, size=size)
    icon = QIcon()
    icon.addPixmap(pm)
    icon.addPixmap(pm, QIcon.Selected)
    return icon


def get_platform_icon_size(size: int = 18) -> QSize:
    """Return a QSize helper for QPushButton.setIconSize."""
    return QSize(size, size)
