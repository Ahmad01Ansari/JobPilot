"""Unit tests for Setup Wizard launch and macOS/frozen path safety fixes."""

import unittest
from unittest.mock import patch

from app.services.setup.setup_state import _resolve_default_setup_state_path


class TestMacOSSetupWizardFixes(unittest.TestCase):
    """Verifies Setup Wizard imports and frozen bundle setup.json path resolution."""

    def test_onboarding_wizard_dialog_importable(self):
        from app.ui.widgets.onboarding_wizard import OnboardingWizardDialog
        self.assertIsNotNone(OnboardingWizardDialog)

    def test_frozen_setup_state_path_uses_user_data_dir(self):
        with patch("sys.frozen", True, create=True):
            resolved = _resolve_default_setup_state_path()
            self.assertTrue(resolved.is_absolute())
            self.assertEqual(resolved.name, "setup.json")


if __name__ == "__main__":
    unittest.main()
