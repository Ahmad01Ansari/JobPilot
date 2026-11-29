"""Multi-row responsive Platform Selector widget with brand icons and combo sync."""

from typing import Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.platform_icons import get_platform_icon, get_platform_icon_size
from app.ui.theme import COLORS


class PlatformSelector(QWidget):
    """Responsive grid platform switcher with brand icons and bidirectional combo_platform sync."""

    platform_changed = Signal(str)

    PLATFORMS = [
        ("linkedin", "LinkedIn", "Easy Apply"),
        ("naukri", "Naukri.com", "Fast Forward"),
        ("indeed", "Indeed", "Smart Apply"),
        ("foundit", "Foundit", "Quick Apply"),
        ("glassdoor", "Glassdoor", "Easy Apply"),
        ("instahyre", "InstaHyre", "Easy Apply"),
        ("wellfound", "Wellfound", "Startup Jobs"),
        ("unstop", "Unstop", "Jobs & Careers"),
        ("internshala", "Internshala", "Jobs & Internships"),
        ("hirist", "Hirist", "Tech Jobs"),
        ("universal", "Universal ATS", "Stagehand AI"),
        ("all", "All Platforms", "Sequential"),
    ]

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.buttons: Dict[str, QPushButton] = {}
        self.cards: Dict[str, QWidget] = {}
        self.card_titles: Dict[str, QLabel] = {}
        self.selected_platform = "linkedin"
        self._setup_ui()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)

        self.lbl_section = QLabel("Target Platform")
        header_row.addWidget(self.lbl_section)
        header_row.addStretch()

        # Backward-compatibility combo_platform
        self.combo_platform = QComboBox()
        for key, name, subtitle in self.PLATFORMS:
            if key != "universal":
                self.combo_platform.addItem(f"{name} ({subtitle})", key)
        self.combo_platform.setVisible(False)
        self.combo_platform.currentIndexChanged.connect(self._on_combo_index_changed)
        header_row.addWidget(self.combo_platform)

        main_layout.addLayout(header_row)

        # Clean 2-row responsive grid container (6 columns per row)
        self.segment_container = QFrame()
        self.segment_container.setObjectName("segment_container")

        grid_layout = QGridLayout(self.segment_container)
        grid_layout.setContentsMargins(6, 6, 6, 6)
        grid_layout.setHorizontalSpacing(6)
        grid_layout.setVerticalSpacing(6)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)

        cols = 6
        for idx, (key, name, subtitle) in enumerate(self.PLATFORMS):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.setIcon(get_platform_icon(key, size=16))
            btn.setIconSize(get_platform_icon_size(16))
            btn.setToolTip(f"{name} — {subtitle}")
            btn.clicked.connect(lambda checked=False, k=key: self.select_platform(k))

            self.buttons[key] = btn
            self.cards[key] = btn
            dummy_lbl = QLabel(name)
            dummy_lbl.setVisible(False)
            self.card_titles[key] = dummy_lbl

            self.btn_group.addButton(btn)
            row, col = divmod(idx, cols)
            grid_layout.addWidget(btn, row, col)

        main_layout.addWidget(self.segment_container)
        self._refresh_styles()
        self.select_platform("linkedin", emit_signal=False)

    def select_platform(self, platform_key: str, emit_signal: bool = True) -> None:
        """Selects a platform, updates button checks, and syncs combo_platform."""
        key = (platform_key or "linkedin").strip().lower()
        if key not in self.buttons:
            key = "linkedin"

        self.selected_platform = key
        for p_key, btn in self.buttons.items():
            btn.setChecked(p_key == key)

        idx = self.combo_platform.findData(key)
        if idx >= 0 and self.combo_platform.currentIndex() != idx:
            self.combo_platform.blockSignals(True)
            self.combo_platform.setCurrentIndex(idx)
            self.combo_platform.blockSignals(False)

        self._refresh_styles()
        if emit_signal:
            self.platform_changed.emit(key)

    def current_platform(self) -> str:
        """Returns the currently active platform key."""
        return self.selected_platform

    def _on_combo_index_changed(self, index: int) -> None:
        """Syncs internal state if external code alters combo_platform."""
        key = self.combo_platform.itemData(index)
        if key and key != self.selected_platform:
            self.select_platform(key, emit_signal=True)

    def _refresh_styles(self) -> None:
        tokens = COLORS
        self.lbl_section.setStyleSheet(f"""
            QLabel {{
                color: {tokens.get('text_muted', '#8B949E')};
                font-size: 11px;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
        """)
        self.segment_container.setStyleSheet(f"""
            QFrame#segment_container {{
                background-color: {tokens.get('surface', '#161B22')};
                border: 1px solid {tokens.get('border', '#262C36')};
                border-radius: 10px;
            }}
        """)

        for key, btn in self.buttons.items():
            is_active = (key == self.selected_platform)
            if is_active:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {tokens.get('primary', '#FF5F15')};
                        color: #FFFFFF;
                        font-size: 12px;
                        font-weight: 700;
                        border-radius: 7px;
                        border: none;
                        padding: 0 10px;
                        text-align: center;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {tokens.get('surface_alt', '#1C2128')};
                        color: {tokens.get('text_muted', '#8B949E')};
                        font-size: 12px;
                        font-weight: 600;
                        border-radius: 7px;
                        border: 1px solid {tokens.get('border', '#262C36')};
                        padding: 0 10px;
                        text-align: center;
                    }}
                    QPushButton:hover {{
                        background-color: {tokens.get('surface_hover', '#262C36')};
                        border-color: {tokens.get('border_light', '#333A46')};
                        color: {tokens.get('text', '#F0F6FC')};
                    }}
                """)
