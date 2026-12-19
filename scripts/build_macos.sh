#!/usr/bin/env bash
# ==============================================================================
# JobPilot Desktop - macOS Distribution Build Script
# Builds native JobPilot.app bundle and .dmg / .zip packages on macOS.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

ARCH="$(uname -m)"
echo "=== Building JobPilot Desktop (macOS ${ARCH}) ==="

# Python interpreter selection
if [ -f ".venv/bin/python" ]; then
    PYTHON_EXEC=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_EXEC="python3"
else
    echo "ERROR: Python 3 not found. Please ensure Python 3.11 is installed."
    exit 1
fi

APP_VERSION="$("$PYTHON_EXEC" -c "import app.version; print(app.version.__version__)" 2>/dev/null || echo "0.4.5-beta")"
echo "Target version: ${APP_VERSION}"

# Ensure PyInstaller is installed
if ! "$PYTHON_EXEC" -m pip show pyinstaller > /dev/null 2>&1; then
    echo "Installing PyInstaller..."
    "$PYTHON_EXEC" -m pip install pyinstaller
fi

# Ensure brand assets (including macOS jobpilot.icns) are generated
echo "Generating multi-platform brand icons..."
"$PYTHON_EXEC" scripts/generate_icons.py

# Clean prior build artifacts
echo "Cleaning old build artifacts..."
rm -rf build/JobPilot dist/JobPilot dist/JobPilot.app dist/*.dmg dist/*.zip

# Build using JobPilot.spec
echo "Running PyInstaller build..."
"$PYTHON_EXEC" -m PyInstaller --clean --noconfirm JobPilot.spec

if [ ! -d "dist/JobPilot.app" ]; then
    echo "ERROR: PyInstaller failed to produce dist/JobPilot.app"
    exit 1
fi

echo "Successfully built dist/JobPilot.app"

# Strip quarantine and stale extended attributes before signing
if command -v xattr >/dev/null 2>&1; then
    xattr -rc "dist/JobPilot.app" 2>/dev/null || true
fi

# Ad-hoc code signing for local execution and Gatekeeper compliance
if command -v codesign >/dev/null 2>&1; then
    echo "Applying ad-hoc code signature to JobPilot.app..."
    codesign --force --deep --sign - "dist/JobPilot.app" || true
fi

# Package 1: Portable ZIP Archive (preserves symlinks and app bundle permissions)
echo "Creating macOS ZIP distribution archive..."
ZIP_NAME="JobPilot-${APP_VERSION}-macos-${ARCH}.zip"
(
    cd dist
    zip -r -y "${ZIP_NAME}" "JobPilot.app"
)
echo "Created dist/${ZIP_NAME}"

# Package 2: DMG Disk Image
DMG_NAME="JobPilot-${APP_VERSION}-macos-${ARCH}.dmg"
echo "Creating macOS DMG installer..."

# Prepare staging folder for DMG with Applications symlink and install guide
DMG_STAGE="dist/dmg_stage"
rm -rf "$DMG_STAGE"
mkdir -p "$DMG_STAGE"
cp -R "dist/JobPilot.app" "$DMG_STAGE/"
ln -s /Applications "$DMG_STAGE/Applications"
cat > "$DMG_STAGE/HOW TO INSTALL.txt" <<'EOF'
JobPilot by Fayvion AI — macOS Installation

1. Drag "JobPilot.app" into the "Applications" folder right next to it.
2. Open JobPilot from your Applications folder (or Spotlight).
3. First-time Gatekeeper notice (if shown):
   Open System Settings -> Privacy & Security -> scroll down and click "Open Anyway" for JobPilot.
4. Future updates will install automatically inside the app when you click "Install Now".
EOF

if command -v hdiutil >/dev/null 2>&1; then
    RW_DMG="dist/JobPilot-temp-rw.dmg"
    rm -f "$RW_DMG"
    hdiutil create -volname "JobPilot" -srcfolder "$DMG_STAGE" -ov -format UDRW "$RW_DMG"

    # Attempt Finder icon-view arrangement when GUI session is available; safe fallback in headless CI
    if command -v osascript >/dev/null 2>&1; then
        MOUNT_DIR="/Volumes/JobPilot"
        if hdiutil attach -readwrite -noverify -noautoopen "$RW_DMG" >/dev/null 2>&1; then
            osascript <<'APPLESCRIPT' || true
tell application "Finder"
    tell disk "JobPilot"
        open
        set current view of container window to icon view
        set toolbar visible of container window to false
        set statusbar visible of container window to false
        set the bounds of container window to {200, 120, 760, 460}
        set viewOptions to the icon view options of container window
        set arrangement of viewOptions to not arranged
        set icon size of viewOptions to 96
        set position of item "JobPilot.app" of container window to {150, 170}
        set position of item "Applications" of container window to {410, 170}
        set position of item "HOW TO INSTALL.txt" of container window to {280, 290}
        close
        open
        update without registering applications
        delay 1
    end tell
end tell
APPLESCRIPT
            sync
            hdiutil detach "$MOUNT_DIR" -quiet || hdiutil detach "$MOUNT_DIR" -force -quiet || true
        fi
    fi

    hdiutil convert "$RW_DMG" -format UDZO -imagekey zlib-level=9 -ov -o "dist/${DMG_NAME}"
    rm -f "$RW_DMG"
    rm -rf "$DMG_STAGE"
    echo "Created dist/${DMG_NAME}"
else
    echo "Warning: hdiutil not found (non-macOS host). Skipping DMG creation."
fi

echo "=== macOS Build Complete ==="
ls -lh dist/JobPilot* || true

