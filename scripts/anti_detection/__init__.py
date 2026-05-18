"""Anti-detection module for bot prevention evasion."""

from .fingerprint_manager import DeviceFingerprint, FingerprintManager
from .proxy_rotator import Proxy, ProxyRotator

__all__ = [
    "DeviceFingerprint",
    "FingerprintManager",
    "Proxy",
    "ProxyRotator",
]

# BehaviorSimulator is only available if playwright is installed
try:
    from .behavior_simulator import BehaviorSimulator
    __all__.append("BehaviorSimulator")
except ImportError:
    BehaviorSimulator = None  # type: ignore
