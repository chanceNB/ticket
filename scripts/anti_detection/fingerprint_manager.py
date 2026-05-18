"""Device fingerprint management for anti-detection.

This module manages device fingerprints to ensure consistency across sessions
and provide isolation between multiple accounts.
"""

import json
import random
from dataclasses import dataclass, asdict
from typing import List, Optional
from pathlib import Path


@dataclass
class DeviceFingerprint:
    """Represents a complete device fingerprint.

    All fields should be consistent with a real device profile to avoid
    detection by anti-bot systems.
    """
    user_agent: str
    resolution: str
    timezone: str
    locale: str
    webgl_vendor: str
    webgl_renderer: str
    fonts: List[str]
    platform: str
    color_depth: int
    pixel_ratio: float
    cores: int
    memory: int


class FingerprintManager:
    """Manages device fingerprints for anti-detection purposes.

    This class generates, stores, and rotates device fingerprints to ensure
    each browser session has consistent and realistic device characteristics.
    """

    # Realistic User-Agent strings for Chrome on Windows
    USER_AGENTS: List[str] = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    ]

    # Common screen resolutions
    RESOLUTIONS: List[str] = [
        '1920,1080',
        '2560,1440',
        '1366,768',
        '1440,900',
        '1536,864',
        '1280,720',
    ]

    # WebGL vendor/renderer combinations
    WEBGL_PROFILES: List[tuple] = [
        ('Google Inc. (NVIDIA)', 'ANGLE (NVIDIA, NVIDIA GeForce GTX 1050 Ti Direct3D11 vs_5_0 ps_5_0, D3D11)'),
        ('Google Inc. (NVIDIA)', 'ANGLE (NVIDIA, NVIDIA GeForce GTX 1060 Direct3D11 vs_5_0 ps_5_0, D3D11)'),
        ('Google Inc. (Intel)', 'ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)'),
        ('Google Inc. (AMD)', 'ANGLE (AMD, AMD Radeon(TM) Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)'),
        ('Apple Inc.', 'Apple M1'),
    ]

    # Common fonts found on real systems
    FONT_SETS: List[List[str]] = [
        ['Arial', 'Arial Black', 'Arial Narrow', 'Calibri', 'Cambria', 'Comic Sans MS',
         'Courier New', 'Georgia', 'Helvetica', 'Impact', 'Segoe UI', 'Tahoma',
         'Times New Roman', 'Trebuchet MS', 'Verdana'],
        ['Arial', 'Calibri', 'Cambria', 'Consolas', 'Constantia', 'Corbel',
         'Courier New', 'Segoe UI', 'Segoe UI Light', 'Segoe UI Semibold',
         'Sitka Banner', 'Sitka Subheading'],
    ]

    # Common platform values
    PLATFORMS: List[str] = [
        'Win32',
        'MacIntel',
    ]

    def __init__(self, storage_path: Optional[str] = None):
        """Initialize the fingerprint manager.

        Args:
            storage_path: Path to store/load fingerprint configurations.
                         If None, fingerprints are not persisted.
        """
        self.storage_path = Path(storage_path) if storage_path else None
        self._fingerprints: dict[str, DeviceFingerprint] = {}
        self._load_fingerprints()

    def generate(self, account_id: Optional[str] = None) -> DeviceFingerprint:
        """Generate a new device fingerprint.

        If account_id is provided and a fingerprint exists for that account,
        returns the existing fingerprint to maintain consistency.

        Args:
            account_id: Optional account identifier for fingerprint persistence.

        Returns:
            A DeviceFingerprint object with consistent device characteristics.
        """
        if account_id and account_id in self._fingerprints:
            return self._fingerprints[account_id]

        webgl_vendor, webgl_renderer = random.choice(self.WEBGL_PROFILES)

        fingerprint = DeviceFingerprint(
            user_agent=random.choice(self.USER_AGENTS),
            resolution=random.choice(self.RESOLUTIONS),
            timezone='Asia/Shanghai',
            locale='zh-CN',
            webgl_vendor=webgl_vendor,
            webgl_renderer=webgl_renderer,
            fonts=random.choice(self.FONT_SETS),
            platform=random.choice(self.PLATFORMS),
            color_depth=24,
            pixel_ratio=random.choice([1.0, 1.25, 1.5]),
            cores=random.choice([4, 6, 8, 12]),
            memory=random.choice([8, 16, 32]),
        )

        if account_id:
            self._fingerprints[account_id] = fingerprint
            self._save_fingerprints()

        return fingerprint

    def rotate(self, account_id: Optional[str] = None) -> DeviceFingerprint:
        """Generate a new fingerprint, replacing any existing one.

        Args:
            account_id: Optional account identifier for fingerprint persistence.

        Returns:
            A new DeviceFingerprint object.
        """
        if account_id and account_id in self._fingerprints:
            del self._fingerprints[account_id]
            self._save_fingerprints()

        return self.generate(account_id)

    def get_fingerprint(self, account_id: str) -> Optional[DeviceFingerprint]:
        """Get the fingerprint for a specific account.

        Args:
            account_id: Account identifier.

        Returns:
            The DeviceFingerprint for the account, or None if not found.
        """
        return self._fingerprints.get(account_id)

    def _load_fingerprints(self) -> None:
        """Load fingerprints from storage file."""
        if not self.storage_path or not self.storage_path.exists():
            return

        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for account_id, fingerprint_data in data.items():
                    self._fingerprints[account_id] = DeviceFingerprint(**fingerprint_data)
        except (json.JSONDecodeError, TypeError, ValueError):
            self._fingerprints = {}

    def _save_fingerprints(self) -> None:
        """Save fingerprints to storage file."""
        if not self.storage_path:
            return

        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            account_id: asdict(fingerprint)
            for account_id, fingerprint in self._fingerprints.items()
        }

        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
