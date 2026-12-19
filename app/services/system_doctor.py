"""System Doctor health-check service for JobPilot by Fayvion AI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import enum
import importlib.util
import os
from pathlib import Path
import platform
import shutil
import sys
from typing import Any, Dict, List

from sqlalchemy import text

from app.db.session import SessionLocal, get_db_session
from app.services.os.app_paths import AppPaths
from app.version import PRODUCT_BYLINE, VERSION


class DoctorCheckStatus(str, enum.Enum):
    """Outcome severity for an individual System Doctor check."""

    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class DoctorCheckItem:
    """Single diagnostic check result with optional remediation hint."""

    name: str
    status: DoctorCheckStatus
    detail: str
    remediation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "detail": self.detail,
            "remediation": self.remediation,
        }


@dataclass
class DoctorReport:
    """Aggregated System Doctor report."""

    checks: List[DoctorCheckItem] = field(default_factory=list)
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def overall_status(self) -> DoctorCheckStatus:
        if any(c.status == DoctorCheckStatus.FAIL for c in self.checks):
            return DoctorCheckStatus.FAIL
        if any(c.status == DoctorCheckStatus.WARN for c in self.checks):
            return DoctorCheckStatus.WARN
        return DoctorCheckStatus.PASS

    def to_dict(self) -> Dict[str, Any]:
        return {
            "product": PRODUCT_BYLINE,
            "version": VERSION,
            "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "generated_at": self.generated_at,
            "overall_status": self.overall_status.value,
            "checks": [c.to_dict() for c in self.checks],
        }

    def format_text(self) -> str:
        lines = [
            f"{PRODUCT_BYLINE} v{VERSION} — System Doctor ({self.overall_status.value})",
            f"Platform: {platform.system()} {platform.release()} ({platform.machine()})",
            "",
        ]
        for item in self.checks:
            lines.append(f"[{item.status.value}] {item.name}: {item.detail}")
            if item.remediation and item.status != DoctorCheckStatus.PASS:
                lines.append(f"       Fix: {item.remediation}")
        return "\n".join(lines)


class SystemDoctorService:
    """Runs non-destructive prerequisite and stability checks across JobPilot."""

    def __init__(self, session_factory=None) -> None:
        self._session_factory = session_factory or SessionLocal

    def run_all(self) -> DoctorReport:
        """Execute all diagnostic checks and return a structured DoctorReport."""
        checks = [
            self._check_python_runtime(),
            self._check_user_data_paths(),
            self._check_sqlite_wal_health(),
            self._check_browser_binary(),
            self._check_stale_profile_locks(),
            self._check_ssl_certificates(),
        ]
        return DoctorReport(checks=checks)

    def _check_python_runtime(self) -> DoctorCheckItem:
        ver_str = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        required = ("PySide6", "sqlalchemy", "selenium", "cryptography")
        missing = [pkg for pkg in required if importlib.util.find_spec(pkg) is None]
        if missing:
            return DoctorCheckItem(
                name="python_runtime",
                status=DoctorCheckStatus.FAIL,
                detail=f"Python {ver_str}, missing packages: {', '.join(missing)}",
                remediation="Run pip install -r requirements.txt inside the project .venv.",
            )
        if sys.version_info < (3, 11):
            return DoctorCheckItem(
                name="python_runtime",
                status=DoctorCheckStatus.WARN,
                detail=f"Python {ver_str} detected (3.11+ recommended).",
                remediation="Upgrade to Python 3.11+ for full compatibility.",
            )
        return DoctorCheckItem(
            name="python_runtime",
            status=DoctorCheckStatus.PASS,
            detail=f"Python {ver_str} with all core runtime dependencies available.",
        )

    def _check_user_data_paths(self) -> DoctorCheckItem:
        try:
            data_dir = Path(AppPaths.get_user_data_dir())
            data_dir.mkdir(parents=True, exist_ok=True)
            probe = data_dir / f".doctor_probe_{os.getpid()}"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return DoctorCheckItem(
                name="user_data_paths",
                status=DoctorCheckStatus.PASS,
                detail=f"Writable user data directory: {data_dir}",
            )
        except Exception as exc:
            return DoctorCheckItem(
                name="user_data_paths",
                status=DoctorCheckStatus.FAIL,
                detail=f"User data directory is not writable: {type(exc).__name__}",
                remediation="Verify filesystem permissions for the JobPilot user data folder.",
            )

    def _check_sqlite_wal_health(self) -> DoctorCheckItem:
        try:
            with get_db_session(self._session_factory) as session:
                session.execute(text("SELECT 1"))
                mode_row = session.execute(text("PRAGMA journal_mode")).fetchone()
                mode = str(mode_row[0]).lower() if mode_row else "unknown"
            if mode == "wal":
                return DoctorCheckItem(
                    name="sqlite_wal_health",
                    status=DoctorCheckStatus.PASS,
                    detail="SQLite connection healthy (journal_mode=wal).",
                )
            return DoctorCheckItem(
                name="sqlite_wal_health",
                status=DoctorCheckStatus.WARN,
                detail=f"SQLite connected, but journal_mode={mode} (expected wal).",
                remediation="Check SQLite engine PRAGMA initialization in app/db/session.py.",
            )
        except Exception as exc:
            return DoctorCheckItem(
                name="sqlite_wal_health",
                status=DoctorCheckStatus.FAIL,
                detail=f"Database health check failed: {type(exc).__name__}",
                remediation="Ensure no external process holds an exclusive lock on the SQLite database.",
            )

    def _check_browser_binary(self) -> DoctorCheckItem:
        candidates = [
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "chrome",
        ]
        for exe in candidates:
            found = shutil.which(exe)
            if found:
                return DoctorCheckItem(
                    name="browser_binary",
                    status=DoctorCheckStatus.PASS,
                    detail=f"Detected browser binary: {found}",
                )

        os_paths: List[Path] = []
        if sys.platform == "darwin":
            os_paths.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
            os_paths.append(Path("/Applications/Chromium.app/Contents/MacOS/Chromium"))
        elif sys.platform == "win32":
            for env_key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                base = os.environ.get(env_key)
                if base:
                    os_paths.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")

        for path in os_paths:
            if path.is_file():
                return DoctorCheckItem(
                    name="browser_binary",
                    status=DoctorCheckStatus.PASS,
                    detail=f"Detected browser binary: {path}",
                )

        return DoctorCheckItem(
            name="browser_binary",
            status=DoctorCheckStatus.WARN,
            detail="Google Chrome or Chromium binary not found in standard paths.",
            remediation="Install Google Chrome or Chromium for browser automation.",
        )

    def _check_stale_profile_locks(self) -> DoctorCheckItem:
        try:
            profiles_dir = Path(AppPaths.get_profiles_dir())
            if not profiles_dir.is_dir():
                return DoctorCheckItem(
                    name="stale_profile_locks",
                    status=DoctorCheckStatus.PASS,
                    detail="No browser profile directories created yet.",
                )
            locks = list(profiles_dir.rglob("SingletonLock"))
            if locks:
                return DoctorCheckItem(
                    name="stale_profile_locks",
                    status=DoctorCheckStatus.WARN,
                    detail=f"Found {len(locks)} browser SingletonLock file(s) in {profiles_dir}.",
                    remediation="Close any stray Chrome instances; JobPilot cleans stale locks on launch.",
                )
            return DoctorCheckItem(
                name="stale_profile_locks",
                status=DoctorCheckStatus.PASS,
                detail="No stale browser profile locks detected.",
            )
        except Exception as exc:
            return DoctorCheckItem(
                name="stale_profile_locks",
                status=DoctorCheckStatus.WARN,
                detail=f"Could not inspect browser profile locks: {type(exc).__name__}",
            )

    def _check_ssl_certificates(self) -> DoctorCheckItem:
        try:
            import certifi

            ca_path = Path(certifi.where())
            if ca_path.is_file():
                return DoctorCheckItem(
                    name="ssl_certificates",
                    status=DoctorCheckStatus.PASS,
                    detail=f"TLS CA bundle available ({ca_path.name}).",
                )
            return DoctorCheckItem(
                name="ssl_certificates",
                status=DoctorCheckStatus.FAIL,
                detail=f"TLS CA bundle path missing: {ca_path}",
                remediation="Reinstall certifi inside the application environment.",
            )
        except Exception as exc:
            return DoctorCheckItem(
                name="ssl_certificates",
                status=DoctorCheckStatus.WARN,
                detail=f"Could not verify certifi CA bundle: {type(exc).__name__}",
            )
