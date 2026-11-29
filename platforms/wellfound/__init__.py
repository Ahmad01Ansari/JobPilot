"""Wellfound (AngelList) automation package for JobPilot."""

from platforms.wellfound.applier import WellfoundApplier
from platforms.wellfound.auth import WellfoundAuth
from platforms.wellfound.browser import WellfoundBrowser, get_default_wellfound_profile_dir
from platforms.wellfound.parser import WellfoundJobParser
from platforms.wellfound.profile_sync import ProfileSyncResult, WellfoundProfileSync
from platforms.wellfound.rotator import WellfoundRotator

__all__ = [
    "ProfileSyncResult",
    "WellfoundApplier",
    "WellfoundAuth",
    "WellfoundBrowser",
    "WellfoundJobParser",
    "WellfoundProfileSync",
    "WellfoundRotator",
    "get_default_wellfound_profile_dir",
]
