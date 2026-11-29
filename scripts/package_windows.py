"""Package the PyInstaller Windows build into a portable zip and Inno Setup installer."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def get_app_version() -> str:
    """Return the canonical application version string."""
    import app.version

    version = getattr(app.version, "__version__", "").strip()
    return version or "0.5.0-beta"


def create_portable_zip(dist_app_dir: Path, zip_path: Path) -> None:
    """Create a zip archive containing the flat contents of dist/JobPilot."""
    if not dist_app_dir.is_dir():
        raise FileNotFoundError(f"Build directory not found: {dist_app_dir}")

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(dist_app_dir.rglob("*")):
            arcname = item.relative_to(dist_app_dir)
            if item.is_dir():
                continue
            zf.write(item, arcname=arcname)


def find_iscc_executable() -> Path | None:
    """Locate the Inno Setup Compiler (ISCC.exe) if installed."""
    which_iscc = shutil.which("iscc")
    if which_iscc:
        return Path(which_iscc)

    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Inno Setup 6"
        / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Inno Setup 6"
        / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def build_installer(iscc_path: Path, app_version: str, iss_script: Path) -> None:
    """Run Inno Setup Compiler to produce the Windows Setup executable."""
    if not iss_script.is_file():
        raise FileNotFoundError(f"Inno Setup script not found: {iss_script}")

    cmd = [str(iscc_path), f"/DAppVersion={app_version}", str(iss_script)]
    subprocess.run(cmd, check=True)


def main() -> int:
    dist_dir = ROOT_DIR / "dist"
    dist_app_dir = dist_dir / "JobPilot"
    app_version = get_app_version()

    zip_path = dist_dir / f"JobPilot-v{app_version}-windows-x64.zip"
    print(f"Packaging portable zip distribution: {zip_path.name}")
    create_portable_zip(dist_app_dir, zip_path)
    print(f"Created portable zip: {zip_path}")

    iscc_path = find_iscc_executable()
    if iscc_path is not None:
        iss_script = ROOT_DIR / "scripts" / "installer_windows.iss"
        print(f"Building Inno Setup installer using {iscc_path}...")
        build_installer(iscc_path, app_version, iss_script)
        setup_exe = dist_dir / f"JobPilot-Setup-v{app_version}-windows-x64.exe"
        if not setup_exe.is_file():
            print(
                f"ERROR: Inno Setup completed but expected installer not found: {setup_exe}",
                file=sys.stderr,
            )
            return 1
        print(f"Created Windows installer: {setup_exe}")
    else:
        print("WARNING: Inno Setup 6 (ISCC.exe) not found. Skipping .exe installer generation.")

    print("Windows packaging complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
