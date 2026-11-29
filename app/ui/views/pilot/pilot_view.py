"""AI Pilot Command Center View for JobPilot Desktop.

Provides a unified single-window conversational copilot where candidates
can talk, type, and trigger real automation actions (search, apply, tailor, rules)
without ever navigating across separate tabs.
"""

from collections import deque
import logging
from typing import Deque, Dict, List, Optional, Tuple
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.services.pilot.pilot_models import (
    InterventionStatus,
    PilotActionType,
    PilotAuthor,
    PilotMessage,
    PilotRuleChange,
    PilotStep,
)
from app.services.pilot.pilot_service import PilotService
from app.ui.theme import COLORS
from app.ui.views.pilot.composer import PilotComposer
from app.ui.views.pilot.tag_bar import SmartTagBar
from app.ui.views.pilot.telemetry_sidebar import PilotTelemetrySidebar
from app.ui.views.pilot.timeline_cards import (
    NeedsYouCard,
    PilotMessageCard,
    RuleChangeCard,
    UserMessageCard,
)

logger = logging.getLogger("JobPilot.PilotView")


class _PilotPromptWorker(QThread):
    """Background worker processing user prompt through PilotService without freezing GUI."""

    prompt_processed = Signal(object)  # PilotMessage

    def __init__(
        self,
        service: PilotService,
        text: str,
        image_paths: Optional[List[str]] = None,
        live_msg_id: Optional[str] = None,
    ):
        super().__init__()
        self._service = service
        self._text = text
        self._image_paths = list(image_paths or [])
        self._live_msg_id = live_msg_id

    def run(self):
        try:
            msg = self._service.process_user_prompt(
                self._text,
                image_paths=self._image_paths,
                live_msg_id=self._live_msg_id,
            )
            self.prompt_processed.emit(msg)
        except Exception as e:
            logger.error("Error processing prompt in worker: %s", str(e), exc_info=True)
            try:
                err_msg = self._service.add_pilot_message(
                    f"An error occurred while executing your request: {e}. Please try again.",
                    action_type=PilotActionType.CHAT,
                )
                self.prompt_processed.emit(err_msg)
            except Exception as inner_e:
                logger.error("Failed to emit error message to timeline: %s", inner_e)
                self.prompt_processed.emit(None)


class _InterventionWorker(QThread):
    """Background worker to resolve interventions (including SMTP outreach dispatch) off the Qt main thread."""

    finished_resolution = Signal(bool, str)

    def __init__(self, service: PilotService, intervention_id: str, answer: str):
        super().__init__()
        self._service = service
        self._intervention_id = intervention_id
        self._answer = answer

    def run(self):
        try:
            ok, msg = self._service.resolve_intervention(self._intervention_id, self._answer)
            self.finished_resolution.emit(bool(ok), str(msg or ""))
        except Exception as e:
            logger.error("Error resolving intervention in worker: %s", str(e), exc_info=True)
            try:
                self._service.add_pilot_message(
                    f"Failed to process approval action: {e}",
                    action_type=PilotActionType.CHAT,
                )
            except Exception:
                pass
            self.finished_resolution.emit(False, str(e))


class PilotView(QWidget):
    """Unified conversational copilot command center."""

    data_updated = Signal()
    service_event_received = Signal(str, object)  # Thread-safe event queue to main thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self.app_state = None
        self._service = PilotService()
        self._active_worker: Optional[_PilotPromptWorker] = None
        self._intervention_worker: Optional[_InterventionWorker] = None
        self._active_workers: List[QThread] = []
        self._active_attachments: List[str] = []
        self._is_busy: bool = False
        self._prompt_queue: Deque[Tuple[str, List[str]]] = deque()
        self._message_cards: Dict[str, QWidget] = {}
        self._latest_pilot_card: Optional[QWidget] = None

        self._build_ui()
        self._subscribe_service_events()
        self._render_initial_timeline()
        self._refresh_telemetry()

        # Telemetry polling timer to refresh gauges during active automation runs
        self._telemetry_timer = QTimer(self)
        self._telemetry_timer.setInterval(3000)
        self._telemetry_timer.timeout.connect(self._refresh_telemetry)
        self._telemetry_timer.start()

    def set_app_state(self, state):
        self.app_state = state
        if hasattr(self.app_state, "subscribe"):
            try:
                self.app_state.subscribe("automation_status", self._on_app_state_automation_status)
            except Exception:
                pass
        # Wire active services from AppState into PilotService
        if self.app_state:
            active_mgr = getattr(self.app_state, "automation_manager", None)
            if active_mgr and hasattr(self._service, "_hook_automation_manager"):
                self._service._automation_service = active_mgr
                self._service._hook_automation_manager(active_mgr)
            active_gw = getattr(self.app_state, "ai_gateway", None)
            if active_gw and getattr(self._service, "ai_gateway", None) is None:
                self._service.ai_gateway = active_gw
                if hasattr(self._service, "intent_router") and self._service.intent_router:
                    self._service.intent_router.ai_gateway = active_gw

    def _on_app_state_automation_status(self, status: str):
        if status in ("IDLE", "COMPLETED", "STOPPED", "FAILED"):
            for c in self._message_cards.values():
                if hasattr(c, "console_box") and c.console_box:
                    c.console_box.mark_completed("Automation halted", is_stopped=(status in ("IDLE", "STOPPED")))

    # -------------------------------------------------------------------------
    # UI Assembly
    # -------------------------------------------------------------------------
    def _build_ui(self):
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── Left Column: Conversation & Command Center ──────────────────────
        main_column = QWidget()
        main_layout = QVBoxLayout(main_column)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(12)

        # Top Header Bar
        header_bar = QHBoxLayout()
        header_title = QLabel("AI PILOT COMMAND CENTER")
        header_title.setStyleSheet(f"color: {COLORS.get('text', '#F0F6FC')}; font-size: 15px; font-weight: bold; letter-spacing: 0.5px;")
        header_bar.addWidget(header_title)

        header_sub = QLabel("Autonomous Career Copilot")
        header_sub.setStyleSheet(f"color: {COLORS.get('text_muted', '#8B949E')}; font-size: 12px; margin-left: 8px;")
        header_bar.addWidget(header_sub)
        header_bar.addStretch()

        # Autopilot Toggle
        self.autopilot_btn = QPushButton("Autopilot: OFF")
        self.autopilot_btn.setCheckable(True)
        self.autopilot_btn.setCursor(Qt.PointingHandCursor)
        self.autopilot_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS.get('surface_alt', '#1C2128')};
                color: {COLORS.get('text_muted', '#8B949E')};
                border: 1px solid {COLORS.get('border', '#262C36')};
                border-radius: 14px;
                padding: 4px 14px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:checked {{
                background-color: {COLORS.get('primary', '#FF5F15')};
                color: #FFFFFF;
                border-color: {COLORS.get('primary', '#FF5F15')};
            }}
        """)
        self.autopilot_btn.toggled.connect(self._toggle_autopilot)
        header_bar.addWidget(self.autopilot_btn)

        main_layout.addLayout(header_bar)

        # Timeline Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self.timeline_container = QWidget()
        self.timeline_container.setStyleSheet("background: transparent;")
        self.timeline_layout = QVBoxLayout(self.timeline_container)
        self.timeline_layout.setContentsMargins(0, 4, 0, 4)
        self.timeline_layout.setSpacing(8)
        self.timeline_layout.addStretch()

        self.scroll_area.setWidget(self.timeline_container)
        main_layout.addWidget(self.scroll_area, 1)

        # Quick Tag Bar
        self.tag_bar = SmartTagBar()
        self.tag_bar.tag_selected.connect(self._on_tag_selected)
        main_layout.addWidget(self.tag_bar)

        # Composer Input
        self.composer = PilotComposer()
        self.composer.message_with_attachments.connect(self._on_prompt_submitted)
        main_layout.addWidget(self.composer)

        root_layout.addWidget(main_column, 1)

        # ── Right Column: Telemetry & Rules Sidebar ─────────────────────────
        self.sidebar = PilotTelemetrySidebar()
        root_layout.addWidget(self.sidebar)

    # -------------------------------------------------------------------------
    # Thread-Safe Service Events & Rendering
    # -------------------------------------------------------------------------
    def _subscribe_service_events(self):
        self.service_event_received.connect(self._handle_service_event_on_main_thread)
        self._service.register_listener(lambda name, payload: self.service_event_received.emit(name, payload))

    def _handle_service_event_on_main_thread(self, event_name: str, payload):
        if event_name == "message_added":
            msg: PilotMessage = payload
            if msg and msg.id not in self._message_cards:
                card = self._create_card_for_message(msg, is_live=True)
                if card:
                    self.timeline_layout.insertWidget(self.timeline_layout.count() - 1, card)
                    self._message_cards[msg.id] = card
                    if msg.author == PilotAuthor.PILOT:
                        self._latest_pilot_card = card
                    while len(self._message_cards) > 30:
                        oldest_id = next(iter(self._message_cards))
                        old_card = self._message_cards.pop(oldest_id)
                        self.timeline_layout.removeWidget(old_card)
                        old_card.deleteLater()
                    self._scroll_to_bottom()
            if msg and (msg.action_type == PilotActionType.STOP_AUTOMATION or any(k in msg.body.lower() for k in ["stop", "cycle finished", "run completed"])):
                for c in self._message_cards.values():
                    if hasattr(c, "console_box") and c.console_box and getattr(c.console_box, "_pulse_timer", None) and c.console_box._pulse_timer.isActive():
                        c.console_box.mark_completed("Automation halted by user", is_stopped=True)
                    elif isinstance(c, NeedsYouCard):
                        c.disable_controls(reason="Automation finished")
            self._refresh_telemetry()
        elif event_name == "step_emitted":
            step = payload
            if step is None or (hasattr(step, "title") and any(k in step.title.lower() for k in ["automation finished", "automation completed", "automation execution completed", "stopped by user", "batch completed", "stopped naturally"])):
                for c in self._message_cards.values():
                    if hasattr(c, "console_box") and c.console_box and getattr(c.console_box, "_pulse_timer", None) and c.console_box._pulse_timer.isActive():
                        is_stop = step is not None and "stop" in step.title.lower()
                        title_summary = step.title if step else "Automation finished"
                        c.console_box.mark_completed(title_summary, is_stopped=is_stop)
                    elif isinstance(c, NeedsYouCard):
                        c.disable_controls(reason="Automation finished")
            if self._latest_pilot_card and hasattr(self._latest_pilot_card, "update_step"):
                self._latest_pilot_card.update_step(step)
        elif event_name == "metrics_updated":
            if self._latest_pilot_card and hasattr(self._latest_pilot_card, "update_metrics"):
                self._latest_pilot_card.update_metrics(payload)
        elif event_name in ("intervention_resolved", "intervention_dismissed"):
            inv_id = getattr(payload, "id", None)
            inv_ans = getattr(payload, "answer", None) or "Resolved in browser"
            for c in self._message_cards.values():
                if isinstance(c, NeedsYouCard):
                    if not inv_id or (c.message.intervention and c.message.intervention.id == inv_id):
                        c.disable_controls(reason=f"Resolved with: {inv_ans}")
                elif hasattr(c, "_intervention_card") and c._intervention_card is not None:
                    ic = c._intervention_card
                    if not inv_id or (ic.message.intervention and ic.message.intervention.id == inv_id):
                        ic.disable_controls(reason=f"Resolved with: {inv_ans}")
            self._refresh_telemetry()
        elif event_name in ("rule_changed", "rule_undone", "intervention_created"):
            self._render_initial_timeline()
            self._refresh_telemetry()
        elif event_name == "data_updated":
            self._refresh_telemetry()
            self.data_updated.emit()

    def _render_initial_timeline(self):
        while self.timeline_layout.count() > 1:
            item = self.timeline_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._message_cards.clear()
        self._latest_pilot_card = None

        timeline = self._service.get_timeline()
        if len(timeline) > 30:
            timeline = timeline[-30:]
        mgr = getattr(self._service, "automation_manager", None)
        is_running = mgr.is_running() if mgr else False
        for idx, msg in enumerate(timeline):
            is_card_live = is_running and (idx == len(timeline) - 1 or msg.action_type == PilotActionType.START_AUTOMATION)
            card = self._create_card_for_message(msg, is_live=is_card_live)
            if card:
                self.timeline_layout.insertWidget(self.timeline_layout.count() - 1, card)
                self._message_cards[msg.id] = card
                if msg.author == PilotAuthor.PILOT:
                    self._latest_pilot_card = card

        self._scroll_to_bottom()

    def _create_card_for_message(self, msg: PilotMessage, is_live: bool = False) -> Optional[QWidget]:
        if msg.author == PilotAuthor.USER:
            return UserMessageCard(msg)

        if msg.intervention and not msg.steps and not (msg.body or "").strip():
            mgr = getattr(self._service, "automation_manager", None)
            if (
                msg.intervention.platform != "email"
                and mgr
                and not mgr.is_running()
                and msg.intervention.status == InterventionStatus.OPEN
            ):
                msg.intervention.status = InterventionStatus.DISMISSED
                msg.intervention.answer = "Automation completed"
            card = NeedsYouCard(msg)
            card.answered.connect(self._on_intervention_answered)
            return card

        if msg.rule_change:
            card = RuleChangeCard(msg)
            card.undo_clicked.connect(self._on_rule_undo_clicked)
            return card

        card = PilotMessageCard(msg, is_live=is_live)
        card.intervention_answered.connect(self._on_intervention_answered)
        return card

    def _scroll_to_bottom(self):
        QTimer.singleShot(50, self._do_scroll)

    def _do_scroll(self):
        sb = self.scroll_area.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _refresh_telemetry(self):
        telemetry = self._service.get_telemetry()
        rules = self._service.get_rules()
        self.sidebar.update_telemetry(telemetry, rules)
        self.autopilot_btn.blockSignals(True)
        self.autopilot_btn.setChecked(rules.get("autopilot_enabled", False))
        self.autopilot_btn.blockSignals(False)
        self.autopilot_btn.setText(f"Autopilot: {'ON' if rules.get('autopilot_enabled') else 'OFF'}")

    # -------------------------------------------------------------------------
    # Interactions
    # -------------------------------------------------------------------------
    def _on_prompt_submitted(self, text: str, image_paths: Optional[List[str]] = None):
        if not text or not text.strip():
            return

        clean_text = text.strip()
        attachments = list(image_paths or [])

        # Enforce single-action constraint: queue message if currently busy
        if self._is_busy:
            self._prompt_queue.append((clean_text, attachments))
            self.composer.editor.setPlaceholderText(
                f"Task queued ({len(self._prompt_queue)} pending). AI Copilot is executing current action..."
            )
            return

        self._is_busy = True
        self.composer.send_btn.setEnabled(False)
        self.composer.send_btn.setText("Working...")
        self.composer.editor.setPlaceholderText("AI Copilot is executing task...")

        # Immediate responsive feedback: display user bubble and active copilot card instantly
        display_user = clean_text if not attachments else f"{clean_text}\n[{len(attachments)} screenshot(s) attached]"
        self._service.add_user_message(display_user)
        live_msg = self._service.add_pilot_message("", action_type=PilotActionType.CHAT)
        self._service.emit_step(live_msg.id, "Agent Thought: Analyzing candidate intent & JobPilot context", status="running")
        self._service.emit_step(live_msg.id, "Agent Inspection: Querying system knowledge base, active records & rules", status="running")

        self._active_attachments = list(attachments)
        self._active_worker = _PilotPromptWorker(
            self._service,
            clean_text,
            image_paths=attachments,
            live_msg_id=live_msg.id,
        )
        self._active_workers.append(self._active_worker)
        self._active_worker.prompt_processed.connect(self._on_prompt_worker_done)
        self._active_worker.finished.connect(lambda w=self._active_worker: self._retire_worker(w))
        self._active_worker.start()

    def _on_prompt_worker_done(self, reply_msg: PilotMessage):
        for p in self._active_attachments:
            PilotComposer._cleanup_temp_paste(p)
        self._active_attachments = []

        # Update existing message card in-place with complete response and completed steps
        if reply_msg and reply_msg.id in self._message_cards:
            card = self._message_cards[reply_msg.id]
            if hasattr(card, "update_message"):
                card.update_message(reply_msg)
            self._scroll_to_bottom()
        elif reply_msg and reply_msg.id not in self._message_cards:
            card = self._create_card_for_message(reply_msg)
            if card:
                self.timeline_layout.insertWidget(self.timeline_layout.count() - 1, card)
                self._message_cards[reply_msg.id] = card
                if reply_msg.author == PilotAuthor.PILOT:
                    self._latest_pilot_card = card
                self._scroll_to_bottom()

        # If more tasks are waiting in queue, process next item sequentially
        if self._prompt_queue:
            next_item = self._prompt_queue.popleft()
            next_text, next_imgs = next_item if isinstance(next_item, tuple) else (next_item, [])
            self.composer.editor.setPlaceholderText(
                f"Processing queued task ({len(self._prompt_queue)} remaining)..."
            )
            self._active_attachments = list(next_imgs)
            self._active_worker = _PilotPromptWorker(self._service, next_text, image_paths=next_imgs)
            self._active_workers.append(self._active_worker)
            self._active_worker.prompt_processed.connect(self._on_prompt_worker_done)
            self._active_worker.finished.connect(lambda w=self._active_worker: self._retire_worker(w))
            self._active_worker.start()
        else:
            self._is_busy = False
            self.composer.send_btn.setEnabled(True)
            self.composer.send_btn.setText("Send")
            self.composer.editor.setPlaceholderText(
                "Ask the Pilot, paste a job URL or screenshot (Ctrl+V), or set a rule..."
            )

        self._refresh_telemetry()
        self.data_updated.emit()

    def _on_tag_selected(self, prompt: str):
        # Directly execute prompt when tag is clicked
        self._on_prompt_submitted(prompt)

    def _on_intervention_answered(self, intervention_id: str, answer: str):
        worker = _InterventionWorker(self._service, intervention_id, answer)
        self._intervention_worker = worker
        self._active_workers.append(worker)
        worker.finished_resolution.connect(self._on_intervention_worker_done)
        worker.finished.connect(lambda w=worker: self._retire_worker(w))
        worker.start()

    def _retire_worker(self, worker: QThread):
        if worker in self._active_workers:
            self._active_workers.remove(worker)
        worker.deleteLater()

    def stop_workers(self, timeout_ms: int = 2500) -> None:
        """Stop telemetry timer, wait for active QThreads, and clean up temp paste attachments."""
        if hasattr(self, "_telemetry_timer") and self._telemetry_timer.isActive():
            self._telemetry_timer.stop()
        for w in list(self._active_workers):
            if w.isRunning():
                w.wait(timeout_ms)
        for p in list(self._active_attachments):
            PilotComposer._cleanup_temp_paste(p)
        self._active_attachments.clear()
        while self._prompt_queue:
            item = self._prompt_queue.popleft()
            if isinstance(item, tuple) and len(item) > 1:
                for p in item[1]:
                    PilotComposer._cleanup_temp_paste(p)

    def closeEvent(self, event):
        self.stop_workers()
        super().closeEvent(event)

    def _on_intervention_worker_done(self, _ok: bool, _msg: str):
        self._refresh_telemetry()
        self.data_updated.emit()
        self._scroll_to_bottom()

    def _on_rule_undo_clicked(self, rule_change_id: str):
        self._service.undo_rule_change(rule_change_id)
        self._render_initial_timeline()
        self._refresh_telemetry()
        self.data_updated.emit()

    def _toggle_autopilot(self, checked: bool):
        self._service.update_rule(
            "pilot.autopilot_enabled",
            checked,
            f"Turn Autopilot {'ON' if checked else 'OFF'}",
        )
        self._refresh_telemetry()
