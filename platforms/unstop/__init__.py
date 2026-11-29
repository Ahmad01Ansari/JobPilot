"""Unstop automation package for JobPilot."""

from platforms.unstop.applier import UnstopApplier
from platforms.unstop.auth import UnstopAuth
from platforms.unstop.browser import UnstopBrowser, get_default_unstop_profile_dir
from platforms.unstop.parser import UnstopJobParser
from platforms.unstop.profile_sync import ProfileSyncResult, UnstopProfileSync
from platforms.unstop.rotator import UnstopRotator

__all__ = [
    "ProfileSyncResult",
    "UnstopApplier",
    "UnstopAuth",
    "UnstopBrowser",
    "UnstopJobParser",
    "UnstopProfileSync",
    "UnstopRotator",
    "get_default_unstop_profile_dir",
]
