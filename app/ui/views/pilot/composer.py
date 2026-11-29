"""Rich prompt and URL composer widget for the JobPilot AI Pilot."""

import os
import time
import uuid
from typing import List

from PySide6.QtCore import QFileInfo, QMimeData, Qt, Signal
from PySide6.QtGui import QImage, QInputMethodEvent, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.services.os import AppPaths
from app.ui.theme import COLORS


class _ComposerTextEdit(QPlainTextEdit):
    """Custom text editor capturing Enter to submit and Shift+Enter for newlines.

    Dynamically manages placeholder visibility during speech-to-text dictation and IME pre-edit
    streaming to eliminate text overlapping and ghosting artifacts.
    """

    submit_pressed = Signal()
    image_pasted = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._default_placeholder: str = ""
        self._has_preedit: bool = False
        self.textChanged.connect(self._on_text_changed)

    def setPlaceholderText(self, text: str) -> None:
        self._default_placeholder = text
        super().setPlaceholderText(text)

    def _update_placeholder_visibility(self) -> None:
        """Hides placeholder immediately whenever any committed or pre-edit text exists."""
        has_content = bool(self.toPlainText()) or self._has_preedit
        current_placeholder = super().placeholderText()
        if has_content and current_placeholder:
            super().setPlaceholderText("")
        elif not has_content and not current_placeholder and self._default_placeholder:
            super().setPlaceholderText(self._default_placeholder)

    def _on_text_changed(self) -> None:
        """Forces placeholder visibility update and repaints the viewport."""
        self._update_placeholder_visibility()
        self.viewport().update()

    def inputMethodEvent(self, event: QInputMethodEvent) -> None:
        """Captures streaming speech-to-text and IME dictation chunks before document commit."""
        preedit = event.preeditString()
        self._has_preedit = bool(preedit)
        self._update_placeholder_visibility()
        super().inputMethodEvent(event)
        if not preedit and not self.toPlainText():
            self._has_preedit = False
            self._update_placeholder_visibility()
        self.viewport().update()

    def canInsertFromMimeData(self, source: QMimeData) -> bool:
        if source and (source.hasImage() or source.hasUrls()):
            return True
        return super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source: QMimeData) -> None:
        if source and source.hasImage():
            raw_img = source.imageData()
            img = raw_img.toImage() if isinstance(raw_img, QPixmap) else raw_img
            if isinstance(img, QImage) and not img.isNull():
                attach_dir = AppPaths.get_user_data_dir() / "pilot_attachments"
                attach_dir.mkdir(parents=True, exist_ok=True)
                out_path = attach_dir / f"paste_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}.png"
                if img.save(str(out_path), "PNG"):
                    self.image_pasted.emit(str(out_path))
                    return
        if source and source.hasUrls():
            handled = False
            for url in source.urls():
                local = url.toLocalFile()
                if local and local.startswith("/.file/id="):
                    resolved = QFileInfo(local).canonicalFilePath()
                    if resolved:
                        local = resolved
                if local and local.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and os.path.isfile(local):
                    self.image_pasted.emit(local)
                    handled = True
            if handled:
                return
        super().insertFromMimeData(source)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not (event.modifiers() & Qt.ShiftModifier):
                event.accept()
                self.submit_pressed.emit()
                return
        super().keyPressEvent(event)


class PilotComposer(QFrame):
    """Bottom input bar for candidate messages, URLs, screenshots, and commands."""

    message_submitted = Signal(str)
    message_with_attachments = Signal(str, list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._attachments: List[str] = []
        self.setStyleSheet(f"""
            PilotComposer {{
                background-color: {COLORS.get('surface', '#161B22')};
                border: 1px solid {COLORS.get('border', '#262C36')};
                border-radius: 12px;
                padding: 4px;
            }}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 6)
        outer.setSpacing(6)

        self.attach_strip = QWidget()
        self.attach_layout = QHBoxLayout(self.attach_strip)
        self.attach_layout.setContentsMargins(0, 0, 0, 0)
        self.attach_layout.setSpacing(6)
        self.attach_layout.addStretch(1)
        self.attach_strip.hide()
        outer.addWidget(self.attach_strip)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        self.attach_btn = QPushButton("+ Image")
        self.attach_btn.setFixedSize(76, 36)
        self.attach_btn.setCursor(Qt.PointingHandCursor)
        self.attach_btn.setToolTip("Attach JD/email screenshots (PNG, JPG, WEBP) or paste with Ctrl+V")
        self.attach_btn.setStyleSheet("""
            QPushButton {
                background-color: #2D333B;
                color: #FFFFFF;
                border: 1px solid #4B5563;
                border-radius: 8px;
                font-weight: 600;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #374151;
                border-color: #9CA3AF;
            }
        """)
        self.attach_btn.clicked.connect(self._pick_images)
        row.addWidget(self.attach_btn)

        self.editor = _ComposerTextEdit()
        self.editor.setPlaceholderText("Ask the Pilot, paste a job URL or screenshot (Ctrl+V), or set a rule...")
        self.editor.setFixedHeight(48)
        self.editor.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {COLORS.get('surface', '#161B22')};
                color: {COLORS.get('text', '#F0F6FC')};
                border: none;
                font-size: 13px;
                line-height: 1.4;
                placeholder-text-color: {COLORS.get('text_dark', '#6E7681')};
            }}
        """)
        self.editor.submit_pressed.connect(self._handle_submit)
        self.editor.image_pasted.connect(self.add_attachment)
        row.addWidget(self.editor, 1)

        self.send_btn = QPushButton("Send")
        self.send_btn.setFixedSize(82, 36)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS.get('primary', '#FF5F15')};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: {COLORS.get('primary_hover', '#E04F0B')};
            }}
            QPushButton:disabled {{
                background-color: #374151;
                color: #F9FAFB;
                border: 1px solid #4B5563;
            }}
        """)
        self.send_btn.clicked.connect(self._handle_submit)
        row.addWidget(self.send_btn)
        outer.addLayout(row)

    def _pick_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Job Screenshots",
            "",
            "Images (*.png *.jpg *.jpeg *.webp)",
        )
        for fp in files:
            self.add_attachment(fp)

    def add_attachment(self, path: str) -> None:
        if not path or path in self._attachments or len(self._attachments) >= 5:
            return
        self._attachments.append(path)
        self._rebuild_attach_strip()

    def _remove_attachment(self, path: str) -> None:
        if path in self._attachments:
            self._attachments.remove(path)
            self._rebuild_attach_strip()
            self._cleanup_temp_paste(path)

    @staticmethod
    def _cleanup_temp_paste(path: str) -> None:
        try:
            attach_dir = AppPaths.get_user_data_dir() / "pilot_attachments"
            if path and os.path.dirname(os.path.abspath(path)) == os.path.abspath(str(attach_dir)) and os.path.basename(path).startswith("paste_"):
                if os.path.isfile(path):
                    os.unlink(path)
        except OSError:
            pass

    def _rebuild_attach_strip(self) -> None:
        while self.attach_layout.count() > 1:
            item = self.attach_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for idx, path in enumerate(self._attachments):
            chip = QFrame()
            chip.setStyleSheet(
                "background-color: #2D333B; border: 1px solid #4B5563; border-radius: 6px;"
            )
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(8, 3, 5, 3)
            cl.setSpacing(6)
            lbl = QLabel(os.path.basename(path)[:28])
            lbl.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 600; border: none;")
            rm = QPushButton("×")
            rm.setFixedSize(20, 20)
            rm.setCursor(Qt.PointingHandCursor)
            rm.setToolTip("Remove screenshot")
            rm.setStyleSheet(
                "background-color: #DC2626; color: #FFFFFF; border: none; border-radius: 10px; "
                "padding: 0px; font-size: 13px; font-weight: bold;"
            )
            rm.clicked.connect(lambda _=False, p=path: self._remove_attachment(p))
            cl.addWidget(lbl)
            cl.addWidget(rm)
            self.attach_layout.insertWidget(idx, chip)
        self.attach_strip.setVisible(bool(self._attachments))

    def _handle_submit(self):
        text = self.editor.toPlainText().strip()
        attachments = list(self._attachments)
        if text or attachments:
            if not text and attachments:
                text = "Extract JD and draft application email from attached screenshot(s)."
            self.editor.clear()
            self._attachments.clear()
            self._rebuild_attach_strip()
            self.message_with_attachments.emit(text, attachments)
            self.message_submitted.emit(text)

    def set_text(self, text: str):
        self.editor.setPlainText(text)
        self.editor.setFocus()

