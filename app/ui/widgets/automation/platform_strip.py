"""Compact Platform Health & Status Strip component for Automation Control Center.

Displays real-time operational readiness and runtime execution states across
all platforms in a smooth, horizontally scrollable pill bar with brand icons.
"""

from typing import Dict, Optional

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QWidget,
)

from app.ui.platform_icons import get_platform_pixmap
from app.ui.theme import COLORS


class PlatformChip(QFrame):
    """Compact clickable platform health chip displaying brand icon, name, and status dot."""

    chip_clicked = Signal(str)  # platform_name

    def __init__(self, platform_key: str, display_name: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.platform_key = platform_key
        self.display_name = display_name
        self._state = "READY"
        self._safe_info: Dict[str, str] = {
            "Status": "Ready",
            "Configured": "Yes",
            "Mode": "Standard",
        }

        self.setObjectName("platform_chip")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(28)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 10, 4)
        layout.setSpacing(6)
        layout.setSizeConstraint(QLayout.SetFixedSize)

        # Brand Icon
        self.lbl_icon = QLabel()
        self.lbl_icon.setFixedSize(15, 15)
        self.lbl_icon.setPixmap(get_platform_pixmap(self.platform_key, size=15))
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.lbl_icon)

        # Platform Name
        self.lbl_name = QLabel(self.display_name)
        layout.addWidget(self.lbl_name)

        # Status Dot + Short State
        self.dot = QLabel("●")
        self.dot.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.dot)

        self.lbl_status = QLabel("Ready")
        layout.addWidget(self.lbl_status)

        self._refresh_styles()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.chip_clicked.emit(self.platform_key)
        super().mousePressEvent(event)

    def set_state(self, state: str, safe_info: Optional[Dict[str, str]] = None) -> None:
        """Updates display state and metadata tooltip."""
        self._state = (state or "READY").upper()
        if safe_info:
            self._safe_info.update(safe_info)

        display_text = self._state.replace("_", " ").title()
        self.lbl_status.setText(display_text)

        tooltip_lines = [f"<b>{self.display_name}</b>", f"State: {display_text}"]
        for k, v in self._safe_info.items():
            if k not in ("password", "secret", "token", "cookie", "username"):
                tooltip_lines.append(f"{k}: {v}")
        self.setToolTip("<br>".join(tooltip_lines))

        self._refresh_styles()

    def _refresh_styles(self) -> None:
        tokens = COLORS
        state_colors = {
            "READY": tokens.get("success", "#2EA043"),
            "RUNNING": tokens.get("cyan", "#39C5CF"),
            "PAUSED": tokens.get("warning", "#D29922"),
            "LOGIN_REQUIRED": tokens.get("danger", "#F85149"),
            "MANUAL_REQUIRED": tokens.get("warning", "#D29922"),
            "ERROR": tokens.get("danger", "#F85149"),
            "DISABLED": tokens.get("text_dark", "#6E7681"),
            "NOT_CONFIGURED": tokens.get("text_dark", "#6E7681"),
        }
        color = state_colors.get(self._state, tokens.get("text_muted", "#8B949E"))

        self.setStyleSheet(f"""
            QFrame#platform_chip {{
                background-color: {tokens.get('surface_alt', '#1C2128')};
                border: 1px solid {tokens.get('border', '#262C36')};
                border-radius: 14px;
            }}
            QFrame#platform_chip:hover {{
                background-color: {tokens.get('surface_hover', '#262C36')};
                border-color: {tokens.get('border_light', '#333A46')};
            }}
        """)
        self.dot.setStyleSheet(f"color: {color}; font-size: 8px; background: transparent; border: none;")
        self.lbl_name.setStyleSheet(f"color: {tokens.get('text', '#F0F6FC')}; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        self.lbl_status.setStyleSheet(f"color: {color}; font-size: 10px; font-weight: 700; background: transparent; border: none;")

    def apply_theme(self, tokens: Dict[str, str]) -> None:
        self._refresh_styles()


class PlatformStrip(QFrame):
    """Smoothly scrollable horizontal status strip displaying brand icons and health states."""

    platform_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.chips: Dict[str, PlatformChip] = {}
        self._scroll_anim: Optional[QPropertyAnimation] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setObjectName("platform_strip")
        self.setStyleSheet("""
            QFrame#platform_strip {
                background-color: transparent;
                border: none;
            }
        """)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        lbl_tag = QLabel("PLATFORMS")
        lbl_tag.setStyleSheet(f"""
            color: {COLORS.get('text_muted', '#8B949E')};
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.5px;
            background: transparent;
        """)
        outer.addWidget(lbl_tag)

        self.btn_left = QPushButton("<")
        self.btn_left.setFixedSize(22, 26)
        self.btn_left.setCursor(Qt.PointingHandCursor)
        self.btn_left.clicked.connect(lambda: self._animate_scroll(-220))
        outer.addWidget(self.btn_left)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFixedHeight(32)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(8)

        platforms = [
            ("linkedin", "LinkedIn"),
            ("naukri", "Naukri"),
            ("indeed", "Indeed"),
            ("foundit", "Foundit"),
            ("glassdoor", "Glassdoor"),
            ("instahyre", "InstaHyre"),
            ("wellfound", "Wellfound"),
            ("unstop", "Unstop"),
            ("internshala", "Internshala"),
            ("hirist", "Hirist"),
            ("universal", "Universal ATS"),
        ]

        for key, name in platforms:
            chip = PlatformChip(key, name, container)
            chip.chip_clicked.connect(self.platform_selected.emit)
            self.chips[key] = chip
            layout.addWidget(chip)

        layout.addStretch()
        self.scroll_area.setWidget(container)
        outer.addWidget(self.scroll_area, 1)

        self.btn_right = QPushButton(">")
        self.btn_right.setFixedSize(22, 26)
        self.btn_right.setCursor(Qt.PointingHandCursor)
        self.btn_right.clicked.connect(lambda: self._animate_scroll(220))
        outer.addWidget(self.btn_right)

        nav_style = f"""
            QPushButton {{
                background-color: {COLORS.get('surface_alt', '#1C2128')};
                color: {COLORS.get('text_muted', '#8B949E')};
                border: 1px solid {COLORS.get('border', '#262C36')};
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {COLORS.get('surface_hover', '#262C36')};
                color: {COLORS.get('text', '#F0F6FC')};
            }}
        """
        self.btn_left.setStyleSheet(nav_style)
        self.btn_right.setStyleSheet(nav_style)

    def _animate_scroll(self, delta: int) -> None:
        """Smoothly animate horizontal scroll offset."""
        bar = self.scroll_area.horizontalScrollBar()
        target = max(0, min(bar.maximum(), bar.value() + delta))
        self._scroll_anim = QPropertyAnimation(bar, b"value", self)
        self._scroll_anim.setDuration(220)
        self._scroll_anim.setStartValue(bar.value())
        self._scroll_anim.setEndValue(target)
        self._scroll_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._scroll_anim.start()

    def update_platform(self, platform_key: str, state: str, safe_info: Optional[Dict[str, str]] = None) -> None:
        """Updates state for a specific platform chip."""
        key = (platform_key or "").strip().lower()
        if key in self.chips:
            self.chips[key].set_state(state, safe_info)

    def set_platform_readiness(
        self,
        linkedin_ready: bool = True,
        naukri_ready: bool = True,
        indeed_ready: bool = True,
        foundit_ready: bool = True,
        glassdoor_ready: bool = True,
        instahyre_ready: bool = True,
    ) -> None:
        """Updates chip states based on platform enabled/readiness flags."""
        self.update_platform("linkedin", "READY" if linkedin_ready else "DISABLED")
        self.update_platform("naukri", "READY" if naukri_ready else "DISABLED")
        self.update_platform("indeed", "READY" if indeed_ready else "DISABLED")
        self.update_platform("foundit", "READY" if foundit_ready else "DISABLED")
        self.update_platform("glassdoor", "READY" if glassdoor_ready else "DISABLED")
        self.update_platform("instahyre", "READY" if instahyre_ready else "DISABLED")

    def apply_theme(self, tokens: Dict[str, str]) -> None:
        for chip in self.chips.values():
            chip.apply_theme(tokens)
