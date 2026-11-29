"""Unit tests for base64 multimodal screenshot-to-email outreach and Regards signature."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import patch

from modules.ai.vision_outreach import (
    encode_images_to_base64,
    extract_and_draft_from_images,
    extract_email_from_text,
)
from app.services.pilot.pilot_service import PilotService


class TestVisionOutreach(unittest.TestCase):
    """Validates base64 image encoding, fallback email extraction, and Regards signature."""

    def test_extract_email_from_text(self) -> None:
        self.assertEqual(
            extract_email_from_text("Please send my resume to hr.team@acmecorp.io for this role"),
            "hr.team@acmecorp.io",
        )
        self.assertEqual(extract_email_from_text("No email here"), "")

    def test_encode_multiple_images_base64(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "shot1.png")
            p2 = os.path.join(tmp, "shot2.jpg")
            with open(p1, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\nfake1")
            with open(p2, "wb") as f:
                f.write(b"\xff\xd8\xff\xe0fake2")

            encoded = encode_images_to_base64([p1, p2])
            self.assertEqual(len(encoded), 2)
            self.assertEqual(encoded[0]["mime_type"], "image/png")
            self.assertEqual(encoded[1]["mime_type"], "image/jpeg")
            self.assertTrue(len(encoded[0]["b64"]) > 0)

    def test_extract_and_draft_prefers_prompt_email_when_missing_in_ss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, "jd.png")
            with open(p1, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\nfakejd")

            mock_json = (
                '{"recipient_email": "", "job_title": "Python Backend Developer", '
                '"company": "Acme AI", "jd_summary": "FastAPI + SQL", '
                '"email_subject": "Application: Python Backend Developer", '
                '"email_body": "Dear Hiring Team,\\n\\nI am excited to apply."}'
            )
            with patch("modules.ai.vision_outreach._call_openai_compat_vision", return_value=mock_json), patch(
                "modules.ai.vision_outreach._call_gemini_vision", return_value=mock_json
            ):
                res = extract_and_draft_from_images(
                    [p1],
                    user_prompt="send to careers@acme.ai for this JD",
                    candidate_profile={"name": "Ahmad Raza", "skills": ["Python", "FastAPI"]},
                )
            self.assertEqual(res["recipient_email"], "careers@acme.ai")
            self.assertEqual(res["job_title"], "Python Backend Developer")
            self.assertEqual(res["company"], "Acme AI")
            self.assertEqual(res["image_count"], 1)

    def test_mandatory_regards_signature(self) -> None:
        sig = PilotService._build_regards_signature(
            cand_name="Ahmad Raza",
            cand_phone="+91-9999999999",
            cand_email="ahmad@example.com",
            cand_linkedin="https://linkedin.com/in/ahmad",
            cand_github="https://github.com/Ahmad10Raza",
        )
        self.assertIn("Best regards,", sig)
        self.assertIn("Ahmad Raza", sig)
        self.assertIn("Phone: +91-9999999999", sig)
        self.assertIn("Email: ahmad@example.com", sig)
        self.assertIn("LinkedIn: https://linkedin.com/in/ahmad", sig)
        self.assertIn("GitHub: https://github.com/Ahmad10Raza", sig)


if __name__ == "__main__":
    unittest.main()
