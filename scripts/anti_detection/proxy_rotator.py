"""Proxy pool rotation for IP-based anti-detection.

This module provides proxy pool management with automatic rotation,
health checking, and failure tracking to maintain reliable connections.
"""

import json
import random
import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from pathlib import Path
from enum import Enum


class ProxyStatus(Enum):
    """Proxy health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    BANNED = "banned"


@dataclass
class Proxy:
    """Represents a proxy server configuration.

    Attributes:
        host: Proxy server hostname or IP.
        port: Proxy server port.
        username: Optional authentication username.
        password: Optional authentication password.
        provider: Proxy service provider name.
        protocol: Proxy protocol (http, https, socks5).
    """
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    provider: str = "unknown"
    protocol: str = "http"

    def __str__(self) -> str:
        """Return proxy URL string."""
        if self.username and self.password:
            return f"{self.protocol}://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"{self.protocol}://{self.host}:{self.port}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert proxy to dictionary."""
        return {
            'host': self.host,
            'port': self.port,
            'username': self.username,
            'password': self.password,
            'provider': self.provider,
            'protocol': self.protocol,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Proxy':
        """Create Proxy from dictionary."""
        return cls(**data)


@dataclass
class ProxyHealth:
    """Tracks proxy health metrics."""
    status: ProxyStatus = ProxyStatus.HEALTHY
    success_count: int = 0
    failure_count: int = 0
    last_used: Optional[float] = None
    last_failed: Optional[float] = None
    consecutive_failures: int = 0


class ProxyRotator:
    """Manages a pool of proxies with rotation and health checking.

    This class provides automatic proxy rotation, health tracking,
    and failover support for anti-detection browsing.
    """

    # Health check thresholds
    MAX_CONSECUTIVE_FAILURES = 3
    FAILURE_COOLDOWN_SECONDS = 300  # 5 minutes
    HEALTH_CHECK_INTERVAL = 600  # 10 minutes

    def __init__(self, rotation_mode: str = "random"):
        """Initialize the proxy rotator.

        Args:
            rotation_mode: Rotation mode - "random", "round_robin", or "weighted".
        """
        self.proxies: List[Proxy] = []
        self._health: Dict[str, ProxyHealth] = {}
        self._current_index: int = 0
        self.rotation_mode = rotation_mode
        self._last_health_check: float = 0

    def add_proxy(self, proxy: Proxy) -> None:
        """Add a proxy to the pool.

        Args:
            proxy: Proxy configuration to add.
        """
        proxy_key = self._get_proxy_key(proxy)
        if proxy_key not in [self._get_proxy_key(p) for p in self.proxies]:
            self.proxies.append(proxy)
            self._health[proxy_key] = ProxyHealth()

    def remove_proxy(self, proxy: Proxy) -> bool:
        """Remove a proxy from the pool.

        Args:
            proxy: Proxy configuration to remove.

        Returns:
            True if removed, False if not found.
        """
        proxy_key = self._get_proxy_key(proxy)
        for i, p in enumerate(self.proxies):
            if self._get_proxy_key(p) == proxy_key:
                self.proxies.pop(i)
                del self._health[proxy_key]
                return True
        return False

    def load_from_file(self, filepath: str) -> int:
        """Load proxies from a JSON file.

        Expected format:
        {
            "proxies": [
                {"host": "1.2.3.4", "port": 8080, ...},
                ...
            ]
        }

        Args:
            filepath: Path to JSON file.

        Returns:
            Number of proxies loaded.
        """
        path = Path(filepath)
        if not path.exists():
            return 0

        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            loaded = 0
            for proxy_data in data.get('proxies', []):
                try:
                    proxy = Proxy.from_dict(proxy_data)
                    self.add_proxy(proxy)
                    loaded += 1
                except (TypeError, ValueError):
                    continue

            return loaded

        except json.JSONDecodeError:
            return 0

    def save_to_file(self, filepath: str) -> bool:
        """Save current proxy list to a JSON file.

        Args:
            filepath: Path to save to.

        Returns:
            True if successful, False otherwise.
        """
        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                'proxies': [proxy.to_dict() for proxy in self.proxies]
            }

            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            return True

        except (IOError, OSError):
            return False

    def get_next(self) -> Optional[Proxy]:
        """Get the next available proxy.

        Returns:
            A healthy Proxy or None if no proxies available.
        """
        self._cleanup_failed_proxies()

        available = self._get_available_proxies()
        if not available:
            return None

        if self.rotation_mode == "random":
            proxy = random.choice(available)
        elif self.rotation_mode == "round_robin":
            healthy_indices = [
                i for i, p in enumerate(self.proxies)
                if p in available
            ]
            idx = healthy_indices[self._current_index % len(healthy_indices)]
            proxy = self.proxies[idx]
            self._current_index += 1
        else:  # weighted - prefer healthier proxies
            weights = [
                self._get_proxy_weight(p) for p in available
            ]
            proxy = random.choices(available, weights=weights, k=1)[0]

        # Update usage stats
        proxy_key = self._get_proxy_key(proxy)
        health = self._health.get(proxy_key)
        if health:
            health.last_used = time.time()

        return proxy

    def mark_success(self, proxy: Proxy) -> None:
        """Mark a proxy as successfully used.

        Args:
            proxy: The proxy that succeeded.
        """
        proxy_key = self._get_proxy_key(proxy)
        health = self._health.get(proxy_key)
        if health:
            health.success_count += 1
            health.consecutive_failures = 0
            health.status = ProxyStatus.HEALTHY

    def mark_failed(self, proxy: Proxy, reason: str = "") -> None:
        """Mark a proxy as failed.

        Args:
            proxy: The proxy that failed.
            reason: Optional failure reason.
        """
        proxy_key = self._get_proxy_key(proxy)
        health = self._health.get(proxy_key)
        if health:
            health.failure_count += 1
            health.consecutive_failures += 1
            health.last_failed = time.time()

            if health.consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                health.status = ProxyStatus.FAILED

    def get_playwright_proxy_config(self, proxy: Proxy) -> Dict[str, Any]:
        """Convert proxy to Playwright proxy configuration.

        Args:
            proxy: Proxy to convert.

        Returns:
            Dictionary suitable for Playwright browser context.
        """
        config: Dict[str, Any] = {
            'server': f'{proxy.protocol}://{proxy.host}:{proxy.port}'
        }

        if proxy.username and proxy.password:
            config['username'] = proxy.username
            config['password'] = proxy.password

        return config

    def get_selenium_proxy_config(self, proxy: Proxy) -> str:
        """Convert proxy to Selenium proxy configuration string.

        Args:
            proxy: Proxy to convert.

        Returns:
            Proxy URL string.
        """
        return str(proxy)

    def get_stats(self) -> Dict[str, Any]:
        """Get proxy pool statistics.

        Returns:
            Dictionary with health statistics.
        """
        total = len(self.proxies)
        healthy = sum(
            1 for h in self._health.values()
            if h.status == ProxyStatus.HEALTHY
        )
        failed = sum(
            1 for h in self._health.values()
            if h.status == ProxyStatus.FAILED
        )

        return {
            'total': total,
            'healthy': healthy,
            'failed': failed,
            'available': healthy,
        }

    def _get_proxy_key(self, proxy: Proxy) -> str:
        """Generate unique key for a proxy."""
        return f"{proxy.host}:{proxy.port}"

    def _get_available_proxies(self) -> List[Proxy]:
        """Get list of available (non-failed) proxies."""
        available: List[Proxy] = []
        for proxy in self.proxies:
            proxy_key = self._get_proxy_key(proxy)
            health = self._health.get(proxy_key)

            if health and health.status in (ProxyStatus.HEALTHY, ProxyStatus.DEGRADED):
                available.append(proxy)

        return available

    def _cleanup_failed_proxies(self) -> None:
        """Reset failed proxies that have cooled down."""
        now = time.time()
        for proxy_key, health in self._health.items():
            if health.status == ProxyStatus.FAILED:
                if health.last_failed:
                    elapsed = now - health.last_failed
                    if elapsed > self.FAILURE_COOLDOWN_SECONDS:
                        health.status = ProxyStatus.DEGRADED
                        health.consecutive_failures = 0

    def _get_proxy_weight(self, proxy: Proxy) -> float:
        """Calculate weight for weighted selection."""
        proxy_key = self._get_proxy_key(proxy)
        health = self._health.get(proxy_key)

        if not health:
            return 1.0

        # Higher success rate = higher weight
        total = health.success_count + health.failure_count
        if total == 0:
            return 1.0

        success_rate = health.success_count / total
        return max(0.1, success_rate * 2)
