"""Playwright browser driver with anti-detection features."""

import asyncio
import random
import logging
from typing import Optional, Dict, Any, List, Callable
from pathlib import Path

from playwright.async_api import async_playwright, Page, Browser, BrowserContext

from scripts.drivers.stealth_config import StealthConfig

logger = logging.getLogger(__name__)


class PlaywrightDriver:
    """Async Playwright driver with stealth mode and anti-detection."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.stealth = StealthConfig()
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    @classmethod
    async def create(cls, config: Optional[Dict[str, Any]] = None) -> "PlaywrightDriver":
        """Factory method to create and initialize driver."""
        driver = cls(config)
        await driver.start()
        return driver

    async def start(self, headless: bool = False) -> None:
        """Start browser with stealth configuration."""
        self._playwright = await async_playwright().start()

        # Browser launch options
        launch_options = {
            "headless": headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-web-security",
                "--disable-features=IsolateOrigins,site-per-process",
                f"--window-size={self.stealth.viewport['width']},{self.stealth.viewport['height']}",
            ]
        }

        self._browser = await self._playwright.chromium.launch(**launch_options)

        # Context configuration
        context_options = {
            "viewport": self.stealth.viewport,
            "user_agent": self.stealth.user_agent,
            "locale": self.stealth.locale,
            "timezone_id": self.stealth.timezone,
            "geolocation": self.stealth.geolocation,
            "permissions": ["geolocation"],
        }

        self._context = await self._browser.new_context(**context_options)

        # Inject anti-detection scripts
        await self._context.add_init_script(self.stealth.get_page_script())

        self._page = await self._context.new_page()
        logger.info("Playwright driver started with stealth mode")

    async def stop(self) -> None:
        """Stop browser and cleanup."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        logger.info("Playwright driver stopped")

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    # Navigation methods
    async def goto(self, url: str, wait_until: str = "networkidle") -> None:
        """Navigate to URL."""
        if not self._page:
            raise RuntimeError("Driver not started")
        await self._page.goto(url, wait_until=wait_until)
        logger.debug(f"Navigated to: {url}")

    async def reload(self) -> None:
        """Reload current page."""
        if self._page:
            await self._page.reload()

    async def go_back(self) -> None:
        """Go back in history."""
        if self._page:
            await self._page.go_back()

    # Element methods
    async def find(self, selector: str, timeout: int = 5000) -> Optional[Any]:
        """Find element by selector."""
        if not self._page:
            return None
        try:
            return await self._page.wait_for_selector(selector, timeout=timeout)
        except Exception:
            return None

    async def find_all(self, selector: str) -> List[Any]:
        """Find all elements matching selector."""
        if not self._page:
            return []
        return await self._page.query_selector_all(selector)

    async def exists(self, selector: str) -> bool:
        """Check if element exists."""
        return await self.find(selector, timeout=1000) is not None

    # Interaction methods
    async def click(self, selector: str, human_like: bool = True) -> bool:
        """Click element."""
        element = await self.find(selector)
        if not element:
            return False

        try:
            if human_like:
                await element.hover()
                await asyncio.sleep(random.uniform(0.1, 0.3))
            await element.click()
            return True
        except Exception as e:
            logger.error(f"Click failed: {e}")
            return False

    async def fill(self, selector: str, text: str, human_like: bool = True) -> bool:
        """Fill input field."""
        element = await self.find(selector)
        if not element:
            return False

        try:
            await element.clear()
            if human_like:
                for char in text:
                    await element.type(char, delay=random.uniform(50, 150))
            else:
                await element.fill(text)
            return True
        except Exception as e:
            logger.error(f"Fill failed: {e}")
            return False

    async def select_option(self, selector: str, value: str) -> bool:
        """Select dropdown option."""
        element = await self.find(selector)
        if not element:
            return False
        try:
            await element.select_option(value)
            return True
        except Exception as e:
            logger.error(f"Select failed: {e}")
            return False

    # Wait methods
    async def wait_for_selector(self, selector: str, timeout: int = 5000) -> bool:
        """Wait for element to appear."""
        return await self.find(selector, timeout) is not None

    async def wait_for_load(self, state: str = "networkidle") -> None:
        """Wait for page load state."""
        if self._page:
            await self._page.wait_for_load_state(state)

    async def wait_for_network_idle(self, timeout: int = 10000) -> None:
        """Wait for network to be idle."""
        if self._page:
            await self._page.wait_for_load_state("networkidle", timeout=timeout)

    # Content methods
    async def get_text(self, selector: str) -> str:
        """Get element text content."""
        element = await self.find(selector)
        if element:
            return await element.inner_text() or ""
        return ""

    async def get_attribute(self, selector: str, attribute: str) -> str:
        """Get element attribute."""
        element = await self.find(selector)
        if element:
            return await element.get_attribute(attribute) or ""
        return ""

    async def get_input_value(self, selector: str) -> str:
        """Get input field value."""
        element = await self.find(selector)
        if element:
            return await element.input_value() or ""
        return ""

    # Page info
    @property
    def url(self) -> str:
        """Get current URL."""
        return self._page.url if self._page else ""

    @property
    def title(self) -> str:
        """Get page title."""
        return self._page.title() if self._page else ""

    async def get_content(self) -> str:
        """Get page HTML content."""
        return await self._page.content() if self._page else ""

    # Screenshot methods
    async def screenshot(self, path: Optional[str] = None) -> Optional[bytes]:
        """Take screenshot."""
        if not self._page:
            return None

        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            await self._page.screenshot(path=path)
            logger.debug(f"Screenshot saved: {path}")
            return None
        else:
            return await self._page.screenshot()

    # Cookie/Storage methods
    async def set_cookie(self, name: str, value: str, domain: str = "") -> None:
        """Set cookie."""
        if self._context:
            cookie = {"name": name, "value": value, "domain": domain or self.url}
            await self._context.add_cookies([cookie])

    async def get_cookies(self) -> List[Dict]:
        """Get all cookies."""
        return await self._context.cookies() if self._context else []

    async def clear_cookies(self) -> None:
        """Clear all cookies."""
        if self._context:
            await self._context.clear_cookies()

    async def set_local_storage(self, key: str, value: str) -> None:
        """Set localStorage item."""
        if self._page:
            await self._page.evaluate(f"localStorage.setItem('{key}', '{value}')")

    # Human-like behavior
    async def human_like_click(self, selector: str) -> bool:
        """Perform human-like click with random delays."""
        element = await self.find(selector)
        if not element:
            return False

        try:
            box = await element.bounding_box()
            if box:
                # Random position within element
                x = box["x"] + box["width"] * random.uniform(0.3, 0.7)
                y = box["y"] + box["height"] * random.uniform(0.3, 0.7)

                await self._page.mouse.move(x, y)
                await asyncio.sleep(random.uniform(0.1, 0.3))
                await self._page.mouse.down()
                await asyncio.sleep(random.uniform(0.05, 0.15))
                await self._page.mouse.up()
                return True
        except Exception as e:
            logger.error(f"Human-like click failed: {e}")

        return await self.click(selector, human_like=False)

    async def human_like_type(self, selector: str, text: str) -> bool:
        """Type text with human-like delays."""
        return await self.fill(selector, text, human_like=True)

    async def random_delay(self, min_sec: float = 0.5, max_sec: float = 2.0) -> None:
        """Add random delay."""
        await asyncio.sleep(random.uniform(min_sec, max_sec))

    async def scroll_to(self, x: int, y: int) -> None:
        """Scroll to position."""
        if self._page:
            await self._page.evaluate(f"window.scrollTo({x}, {y})")

    async def scroll_to_element(self, selector: str) -> bool:
        """Scroll element into view."""
        element = await self.find(selector)
        if element:
            await element.scroll_into_view_if_needed()
            return True
        return False

    # Request interception
    async def intercept_request(self, url_pattern: str, handler: Callable) -> None:
        """Intercept network requests."""
        if self._page:
            await self._page.route(url_pattern, handler)

    @property
    def page(self) -> Optional[Page]:
        """Access underlying Playwright page."""
        return self._page
