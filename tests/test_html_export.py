"""Unit tests for AnalyticsService.export_to_html offline pipeline report."""

import os
import shutil
import tempfile
import unittest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import configure_sqlite_pragmas
from app.services.analytics_service import AnalyticsFilter, AnalyticsService
from app.services.application_service import ApplicationService
from app.services.job_service import JobService


class TestAnalyticsHtmlExport(unittest.TestCase):
    """Verifies self-contained offline HTML export and XSS escaping."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "analytics_html_test.db")
        self.engine = create_engine(f"sqlite:///{self.db_path}", future=True)
        event.listen(self.engine, "connect", configure_sqlite_pragmas)
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            bind=self.engine,
            future=True,
        )
        self.job_service = JobService(session_factory=self.Session)
        self.app_service = ApplicationService(session_factory=self.Session)
        self.analytics_service = AnalyticsService(session_factory=self.Session)

    def tearDown(self):
        self.engine.dispose()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_export_to_html_renders_kpis_and_escapes_xss(self):
        job, _ = self.job_service.create_manual_job(
            title="Python <script>alert(1)</script> Engineer",
            company="Evil & Co",
        )
        self.app_service.create_application(job_id=job.id, status="SUBMITTED")

        html_doc = self.analytics_service.export_to_html(AnalyticsFilter(date_preset="ALL"))

        self.assertTrue(html_doc.startswith("<!DOCTYPE html>"))
        self.assertIn("JobPilot Recruitment Pipeline Report", html_doc)
        self.assertIn("Python &lt;script&gt;alert(1)&lt;/script&gt; Engineer", html_doc)
        self.assertIn("Evil &amp; Co", html_doc)
        self.assertNotIn("<script>alert(1)</script>", html_doc)

    def test_export_to_html_handles_empty_dataset(self):
        html_doc = self.analytics_service.export_to_html(AnalyticsFilter(date_preset="ALL"))
        self.assertIn("No matching applications.", html_doc)


if __name__ == "__main__":
    unittest.main()
