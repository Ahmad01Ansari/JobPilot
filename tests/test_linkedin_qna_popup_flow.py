"""Unit tests for AutomationBridge intervention lifecycle and LinkedIn QnA popup flow."""

import unittest

from app.services.automation_bridge import AutomationBridge
from app.services.automation_events import AutomationInterventionEvent, InterventionType


class TestLinkedInQnAPopupFlow(unittest.TestCase):
    """Verifies stale input clearing, intervention emission, and dismissal."""

    def test_reset_captcha_status_clears_stale_pending_input(self):
        bridge = AutomationBridge()
        bridge.provide_input("stale answer from job 1", intervention_id="iv-1")
        bridge.reset_captcha_status()

        self.assertIsNone(bridge.get_pending_input(clear=False))
        self.assertFalse(bridge.is_captcha_resolved_by_user())
        self.assertFalse(bridge.is_captcha_cancelled_by_user())

    def test_resolve_intervention_delivers_input_and_dismisses(self):
        bridge = AutomationBridge()
        received = []
        dismissed = []
        bridge.on_input_provided = lambda val, iv_id, meta: received.append((val, iv_id))
        bridge.on_dismiss_intervention = lambda iv_id=None: dismissed.append(iv_id)

        bridge.handle_intervention(
            AutomationInterventionEvent(
                run_id="run-1",
                platform="linkedin",
                intervention_type=InterventionType.UNKNOWN_REQUIRED_FIELD,
                message="Need years of Python",
            )
        )
        self.assertTrue(bridge.is_intervention_active())

        bridge.resolve_intervention({"value": "4"}, intervention_id="iv-2")
        self.assertFalse(bridge.is_intervention_active())
        self.assertEqual(bridge.get_pending_input(), "4")
        self.assertEqual(received, [("4", "iv-2")])
        self.assertEqual(dismissed, ["iv-2"])


if __name__ == "__main__":
    unittest.main()
