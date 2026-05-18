"""Base Page Object for Playwright-based page interactions."""

from abc import ABC
from typing import Optional, List, Dict, Any
from playwright.sync_api import Page, Locator, expect
import logging
import time

logger = logging.getLogger(__name__)


class BasePage(ABC):
    """Abstract base class for page objects.

    Provides common interaction methods for Playwright-based page automation.
    Includes human-like behavior simulation and error handling.

    Attributes:
        page: Playwright Page instance
        config: Configuration dictionary containing selectors and settings
        selectors: Cached selectors from config
    """

    DEFAULT_TIMEOUT: int = 5000
    DEFAULT_NAV_TIMEOUT: int = 10000

    def __init__(self, page: Page, config: Dict[str, Any]):
        """Initialize base page with Playwright page and config.

        Args:
            page: Playwright Page instance
            config: Configuration dictionary
        """
        self.page: Page = page
        self.config: Dict[str, Any] = config
        self.selectors: Dict[str, str] = config.get('selectors', {})

    def find(
        self,
        selector: str,
        timeout: int = DEFAULT_TIMEOUT
    ) -> Optional[Locator]:
        """Safely find an element with retry logic.

        Args:
            selector: CSS selector string
            timeout: Maximum wait time in milliseconds

        Returns:
            Locator object if found, None otherwise
        """
        try:
            locator = self.page.locator(selector).first
            locator.wait_for(state='visible', timeout=timeout)
            return locator
        except Exception as e:
            logger.warning(f"Element not found: {selector}, error: {e}")
            return None

    def find_all(
        self,
        selector: str,
        timeout: int = DEFAULT_TIMEOUT
    ) -> List[Locator]:
        """Find all matching elements.

        Args:
            selector: CSS selector string
            timeout: Maximum wait time in milliseconds

        Returns:
            List of Locator objects
        """
        try:
            locator = self.page.locator(selector)
            locator.first.wait_for(state='visible', timeout=timeout)
            return locator.all()
        except Exception as e:
            logger.debug(f"No elements found for selector: {selector}, error: {e}")
            return []

    def click(
        self,
        selector: str,
        force: bool = False,
        human_like: bool = False
    ) -> bool:
        """Safely click an element.

        Args:
            selector: CSS selector string
            force: Force click even if element is not visible
            human_like: Use human-like clicking behavior

        Returns:
            True if click succeeded, False otherwise
        """
        element = self.find(selector)
        if not element:
            logger.warning(f"Click failed: element not found - {selector}")
            return False

        try:
            if human_like:
                self._human_like_click(element)
            elif force:
                element.click(force=True)
            else:
                element.click()
            logger.info(f"Clicked: {selector}")
            return True
        except Exception as e:
            logger.error(f"Click failed for {selector}: {e}")
            return False

    def fill(
        self,
        selector: str,
        value: str,
        clear_first: bool = True
    ) -> bool:
        """Safely fill an input field.

        Args:
            selector: CSS selector string
            value: Value to fill
            clear_first: Clear field before filling

        Returns:
            True if fill succeeded, False otherwise
        """
        element = self.find(selector)
        if not element:
            logger.warning(f"Fill failed: element not found - {selector}")
            return False

        try:
            if clear_first:
                element.clear()
            element.fill(value)
            logger.info(f"Filled {selector} with value")
            return True
        except Exception as e:
            logger.error(f"Fill failed for {selector}: {e}")
            return False

    def get_text(
        self,
        selector: str,
        default: str = ''
    ) -> str:
        """Get element text content.

        Args:
            selector: CSS selector string
            default: Default value if element not found

        Returns:
            Text content or default value
        """
        element = self.find(selector)
        if element:
            try:
                return element.inner_text() or default
            except Exception as e:
                logger.debug(f"Failed to get text from {selector}: {e}")
        return default

    def get_attribute(
        self,
        selector: str,
        attribute: str,
        default: Optional[str] = None
    ) -> Optional[str]:
        """Get element attribute value.

        Args:
            selector: CSS selector string
            attribute: Attribute name
            default: Default value if element not found

        Returns:
            Attribute value or default
        """
        element = self.find(selector)
        if element:
            try:
                return element.get_attribute(attribute) or default
            except Exception as e:
                logger.debug(f"Failed to get attribute {attribute} from {selector}: {e}")
        return default

    def is_visible(
        self,
        selector: str,
        timeout: int = 1000
    ) -> bool:
        """Check if element is visible.

        Args:
            selector: CSS selector string
            timeout: Check timeout in milliseconds

        Returns:
            True if element is visible
        """
        try:
            element = self.page.locator(selector).first
            element.wait_for(state='visible', timeout=timeout)
            return element.is_visible()
        except Exception:
            return False

    def is_enabled(
        self,
        selector: str
    ) -> bool:
        """Check if element is enabled.

        Args:
            selector: CSS selector string

        Returns:
            True if element is enabled
        """
        element = self.find(selector)
        if element:
            try:
                return element.is_enabled()
            except Exception:
                pass
        return False

    def wait_for_navigation(
        self,
        timeout: int = DEFAULT_NAV_TIMEOUT
    ) -> None:
        """Wait for page navigation to complete.

        Args:
            timeout: Maximum wait time in milliseconds
        """
        self.page.wait_for_load_state('networkidle', timeout=timeout)

    def wait_for_selector(
        self,
        selector: str,
        timeout: int = DEFAULT_TIMEOUT
    ) -> bool:
        """Wait for an element to appear.

        Args:
            selector: CSS selector string
            timeout: Maximum wait time in milliseconds

        Returns:
            True if element appeared within timeout
        """
        try:
            self.page.wait_for_selector(selector, state='visible', timeout=timeout)
            return True
        except Exception:
            return False

    def screenshot(
        self,
        name: str,
        path: str = 'logs/screenshots'
    ) -> Optional[str]:
        """Take screenshot for debugging.

        Args:
            name: Screenshot filename (without extension)
            path: Directory to save screenshot

        Returns:
            Full path to saved screenshot or None
        """
        import os

        try:
            os.makedirs(path, exist_ok=True)
            filepath = f"{path}/{name}.png"
            self.page.screenshot(path=filepath)
            logger.info(f"Screenshot saved: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            return None

    def scroll_into_view(
        self,
        selector: str,
        smooth: bool = True
    ) -> bool:
        """Scroll element into view.

        Args:
            selector: CSS selector string
            smooth: Use smooth scrolling

        Returns:
            True if successful
        """
        element = self.find(selector)
        if element:
            try:
                behavior = 'smooth' if smooth else 'auto'
                self.page.evaluate(
                    f"document.querySelector('{selector}').scrollIntoView({{behavior: '{behavior}'}})"
                )
                return True
            except Exception as e:
                logger.debug(f"Failed to scroll {selector}: {e}")
        return False

    def _human_like_click(
        self,
        element: Locator,
        min_delay: float = 0.05,
        max_delay: float = 0.3
    ) -> None:
        """Simulate human-like clicking behavior.

        Args:
            element: Playwright Locator to click
            min_delay: Minimum delay in seconds
            max_delay: Maximum delay in seconds
        """
        import random

        element.hover()
        time.sleep(random.uniform(min_delay, max_delay))
        element.click()
        time.sleep(random.uniform(min_delay / 2, max_delay / 2))

    def _human_like_type(
        self,
        element: Locator,
        text: str,
        min_delay: float = 0.01,
        max_delay: float = 0.05
    ) -> None:
        """Simulate human-like typing behavior.

        Args:
            element: Playwright Locator to type into
            text: Text to type
            min_delay: Minimum delay between keystrokes
            max_delay: Maximum delay between keystrokes
        """
        import random

        for char in text:
            element.type(char, delay=random.uniform(min_delay * 1000, max_delay * 1000))

    def get_url(self) -> str:
        """Get current page URL.

        Returns:
            Current page URL string
        """
        return self.page.url

    def reload(self) -> None:
        """Reload current page."""
        self.page.reload()
        self.wait_for_navigation()
