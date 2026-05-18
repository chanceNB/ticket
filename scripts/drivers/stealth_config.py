"""Stealth configuration for anti-detection browser automation."""

import random
from typing import Dict, Any, Optional


class StealthConfig:
    """Browser stealth configuration to avoid bot detection."""

    # Common user agents
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    ]

    # Screen resolutions
    VIEWPORTS = [
        {'width': 1920, 'height': 1080},
        {'width': 2560, 'height': 1440},
        {'width': 1366, 'height': 768},
        {'width': 1440, 'height': 900},
        {'width': 1536, 'height': 864},
    ]

    def __init__(self):
        self.user_agent = random.choice(self.USER_AGENTS)
        self.viewport = random.choice(self.VIEWPORTS)
        self.locale = 'zh-CN'
        self.timezone = 'Asia/Shanghai'
        self.geolocation = {'latitude': 31.2304, 'longitude': 121.4737}  # Shanghai

    @property
    def platform(self) -> str:
        """Get platform from user agent."""
        if 'Mac' in self.user_agent:
            return 'MacIntel'
        return 'Win32'

    @property
    def vendor(self) -> str:
        """Get navigator vendor."""
        return 'Google Inc.'

    def get_page_script(self) -> str:
        """Get anti-detection JavaScript to inject."""
        return """
        // Override navigator properties
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        Object.defineProperty(navigator, 'plugins', {
            get: () => [
                {name: "Chrome PDF Plugin", filename: "internal-pdf-viewer"},
                {name: "Chrome PDF Viewer", filename: "mhjfbmdgcfjbbpaeojofohoefgiehjai"},
                {name: "Native Client", filename: "internal-nacl-plugin"}
            ]
        });

        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en']
        });

        // Override WebGL properties
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            if (parameter === 37445) {
                return 'Intel Inc.';
            }
            if (parameter === 37446) {
                return 'Intel Iris OpenGL Engine';
            }
            return getParameter(parameter);
        };

        // Hide automation indicators
        delete navigator.__proto__.webdriver;

        // Override permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );

        // Override chrome
        window.chrome = {
            runtime: {},
            app: {
                isInstalled: false,
                getIsInstalled: function() { return false; },
                getDetails: function() { return null; },
                getInstallState: function(cb) { cb({isInstalled: false}); },
                RunningState: {
                    CANNOT_RUN: 'cannot_run',
                    READY_TO_RUN: 'ready_to_run',
                    RUNNING: 'running'
                }
            }
        };

        // Hide Playwright/Selenium indicators
        Object.defineProperty(document, 'documentElement', {
            get: function() {
                const element = document.querySelector('html');
                if (element) {
                    delete element.$x;
                    delete element.$;
                    delete element.$$;
                }
                return element;
            }
        });
        """

    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary."""
        return {
            'user_agent': self.user_agent,
            'viewport': self.viewport,
            'locale': self.locale,
            'timezone': self.timezone,
            'geolocation': self.geolocation,
            'platform': self.platform,
            'vendor': self.vendor,
        }
