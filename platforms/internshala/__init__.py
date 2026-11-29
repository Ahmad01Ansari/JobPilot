"""Internshala automation package for JobPilot."""

from platforms.internshala.applier import InternshalaApplier
from platforms.internshala.auth import InternshalaAuth
from platforms.internshala.browser import InternshalaBrowser, get_default_internshala_profile_dir
from platforms.internshala.parser import InternshalaJobParser
from platforms.internshala.profile_sync import InternshalaProfileSync, ProfileSyncResult
from platforms.internshala.rotator import InternshalaRotator

__all__ = [
    "InternshalaApplier",
    "InternshalaAuth",
    "InternshalaBrowser",
    "InternshalaJobParser",
    "InternshalaProfileSync",
    "InternshalaRotator",
    "ProfileSyncResult",
    "get_default_internshala_profile_dir",
]
