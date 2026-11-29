"""InstaHyre platform automation package."""

from platforms.instahyre.applier import InstahyreApplier
from platforms.instahyre.auth import InstahyreAuth
from platforms.instahyre.browser import InstahyreBrowser, get_default_instahyre_profile_dir
from platforms.instahyre.parser import InstahyreJobParser
from platforms.instahyre.profile_sync import InstahyreProfileSync, ProfileSyncResult
from platforms.instahyre.rotator import InstahyreRotator

__all__ = [
    "InstahyreApplier",
    "InstahyreAuth",
    "InstahyreBrowser",
    "InstahyreJobParser",
    "InstahyreProfileSync",
    "InstahyreRotator",
    "ProfileSyncResult",
    "get_default_instahyre_profile_dir",
]
