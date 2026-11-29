"""Unit tests for EchoTrapGuard and Factual Grounding Audit."""

import unittest

from app.services.ai.echo_trap_guard import EchoTrapGuard
from app.services.ai.prompt_guard import PromptSecurityGuard


class TestEchoTrapGuard(unittest.TestCase):
    """Verifies phrase-lift detection, voice-echo detection, and grounding audit."""

    def test_detects_five_word_phrase_lift_and_ignores_quoted_reference(self):
        posting = "We need someone to translate complex business needs into scalable data pipelines."
        lifted_draft = "In my last role I helped translate complex business needs into scalable data pipelines."
        quoted_draft = 'Against your "translate complex business needs into" requirement, I built ETL jobs.'

        lifts = EchoTrapGuard.detect_phrase_lifts(lifted_draft, posting)
        self.assertTrue(len(lifts) >= 1)
        self.assertIn("translate complex business needs into", lifts)
        self.assertEqual(EchoTrapGuard.detect_phrase_lifts(quoted_draft, posting), [])

    def test_detects_voice_buzzword_echo(self):
        posting = "Looking for a rockstar Python engineer to wear many hats."
        draft = "I am a rockstar Python engineer ready to build APIs."
        echoes = EchoTrapGuard.detect_voice_echoes(draft, posting)
        self.assertEqual(echoes, ["rockstar"])

    def test_grounding_audit_flags_inflated_experience_and_unverified_year(self):
        facts = {
            "years_of_experience": 4,
            "history": "Software Engineer at Acme (2021 - 2025)",
        }
        bad_draft = "With 8 years of experience starting in 2017, I led backend systems."
        good_draft = "With 4 years of experience from 2021 to 2025, I led backend systems."

        issues = EchoTrapGuard.audit_grounding(bad_draft, facts)
        self.assertEqual(len(issues), 2)
        self.assertEqual(EchoTrapGuard.audit_grounding(good_draft, facts), [])

    def test_prompt_guard_optional_grounding_directive(self):
        default_prompt = PromptSecurityGuard.wrap_system_prompt("Base.")
        grounded_prompt = PromptSecurityGuard.wrap_system_prompt("Base.", enforce_grounding=True)

        self.assertNotIn("DRAFTING & GROUNDING RULES", default_prompt)
        self.assertIn("DRAFTING & GROUNDING RULES", grounded_prompt)


if __name__ == "__main__":
    unittest.main()
