"""Ctrip login page object."""

import os
import time
import pickle
import random
import logging
from typing import Optional, Dict, Any, List
from playwright.sync_api import Page, Locator

from scripts.pages.base_page import BasePage

logger = logging.getLogger(__name__)


class CtripLoginPage(BasePage):
    """Ctrip login page object.

    Handles login-related interactions on Ctrip platform including
    QR code login, password login, and cookie management.

    Attributes:
        URL: Ctrip login page URL
        QR_TIMEOUT: Maximum wait time for QR scan in seconds
    """

    URL: str = 'https://passport.ctrip.com/user/login'
    QR_TIMEOUT: int = 120

    def __init__(self, page: Page, config: Dict[str, Any]):
        """Initialize Ctrip login page.

        Args:
            page: Playwright Page instance
            config: Configuration dictionary with selectors and settings
        """
        super().__init__(page, config)
        self.selectors.update({
            'qr_tab': config.get('selectors', {}).get('qr_tab', '[data-testid="qr-login-tab"]'),
            'qr_code': config.get('selectors', {}).get('qr_code', '.qr-code-wrapper, .qr-code-img'),
            'password_tab': config.get('selectors', {}).get('password_tab', '[data-testid="password-login-tab"]'),
            'username_input': config.get('selectors', {}).get('username_input', 'input[name="email"], input[placeholder*="邮箱"], input[placeholder*="手机"]'),
            'password_input': config.get('selectors', {}).get('password_input', 'input[type="password"]'),
            'login_button': config.get('selectors', {}).get('login_button', '.btn-primary, .btn-login, button[type="submit"]'),
            'captcha_container': config.get('selectors', {}).get('captcha_container', '.captcha-container, .captcha-wrapper'),
            'user_avatar': config.get('selectors', {}).get('user_avatar', '.user-avatar, .avatar-wrapper'),
        })

    def navigate(self) -> None:
        """Navigate to login page and wait for load."""
        logger.info(f"Navigating to login page: {self.URL}")
        self.page.goto(self.URL)
        self.wait_for_navigation()

    def login_by_qr(self, timeout: int = QR_TIMEOUT) -> bool:
        """Login using QR code scanning.

        Args:
            timeout: Maximum wait time in seconds for QR scan

        Returns:
            True if login successful, False otherwise
        """
        logger.info("Attempting QR code login")

        try:
            qr_tab = self.find(self.selectors['qr_tab'], timeout=3000)
            if qr_tab:
                self._human_like_click(qr_tab)
                logger.info("Switched to QR login tab")
            else:
                logger.debug("QR tab not found, may already on QR login")

            qr_code = self.find(self.selectors['qr_code'], timeout=10000)
            if not qr_code:
                logger.error("QR code element not found")
                return False

            logger.info("QR code loaded, waiting for user to scan...")

            result = self._wait_for_login_success(timeout)

            if result:
                logger.info("QR login successful")
            else:
                logger.warning("QR login timeout")

            return result

        except Exception as e:
            logger.error(f"QR login failed: {e}")
            return False

    def login_by_password(
        self,
        username: str,
        password: str,
        handle_captcha: bool = False
    ) -> bool:
        """Login using username and password.

        Note: May trigger captcha. Use with caution.

        Args:
            username: Username or email
            password: Password
            handle_captcha: Whether to attempt captcha handling

        Returns:
            True if login succeeded, False otherwise
        """
        logger.info("Attempting password login")

        try:
            password_tab = self.find(self.selectors['password_tab'], timeout=5000)
            if password_tab:
                self._human_like_click(password_tab)
                time.sleep(0.5)

            self.fill(self.selectors['username_input'], username)
            time.sleep(random.uniform(0.1, 0.3))

            self.fill(self.selectors['password_input'], password, clear_first=False)
            time.sleep(random.uniform(0.1, 0.3))

            if handle_captcha and self.is_visible(self.selectors['captcha_container']):
                logger.warning("Captcha detected for password login")
                return False

            login_btn = self.find(self.selectors['login_button'])
            if login_btn:
                self._human_like_click(login_btn)
            else:
                logger.error("Login button not found")
                return False

            time.sleep(2)
            return self._wait_for_login_success(timeout=30)

        except Exception as e:
            logger.error(f"Password login failed: {e}")
            return False

    def _wait_for_login_success(self, timeout: int = 30) -> bool:
        """Wait for login to complete by monitoring URL.

        Args:
            timeout: Maximum wait time in seconds

        Returns:
            True if login successful
        """
        start_time = time.time()
        check_interval = 1.0

        while time.time() - start_time < timeout:
            current_url = self.page.url

            if 'ctrip.com' in current_url and 'login' not in current_url and 'passport' not in current_url:
                logger.info("Login success detected via URL change")
                return True

            if self.is_visible(self.selectors['user_avatar'], timeout=1000):
                logger.info("Login success detected via avatar")
                return True

            if '/my/' in current_url or '/account/' in current_url:
                logger.info("Login success detected via account page")
                return True

            time.sleep(check_interval)

        return False

    def is_logged_in(self) -> bool:
        """Check if currently logged in.

        Returns:
            True if logged in
        """
        return self.is_visible(self.selectors['user_avatar'], timeout=2000)

    def save_cookies(self, filepath: str) -> bool:
        """Save current session cookies to file.

        Args:
            filepath: Path to save cookies

        Returns:
            True if saved successfully
        """
        try:
            cookies = self.page.context.cookies()
            os.makedirs(os.path.dirname(filepath) or '.', exist_ok=True)

            with open(filepath, 'wb') as f:
                pickle.dump(cookies, f)

            logger.info(f"Cookies saved to {filepath}")
            return True

        except Exception as e:
            logger.error(f"Failed to save cookies: {e}")
            return False

    def load_cookies(self, filepath: str) -> bool:
        """Load cookies from file into current context.

        Args:
            filepath: Path to cookie file

        Returns:
            True if loaded successfully
        """
        try:
            if not os.path.exists(filepath):
                logger.debug(f"Cookie file not found: {filepath}")
                return False

            with open(filepath, 'rb') as f:
                cookies = pickle.load(f)

            self.page.context.add_cookies(cookies)
            logger.info(f"Cookies loaded from {filepath}")
            return True

        except Exception as e:
            logger.error(f"Failed to load cookies: {e}")
            return False

    def clear_cookies(self) -> None:
        """Clear all cookies from current context."""
        self.page.context.clear_cookies()
        logger.info("Cookies cleared")

    def logout(self) -> bool:
        """Logout from current session.

        Returns:
            True if logout successful
        """
        try:
            logout_url = 'https://passport.ctrip.com/user/logout'
            self.page.goto(logout_url)
            self.wait_for_navigation()

            time.sleep(1)
            logger.info("Logout completed")
            return True

        except Exception as e:
            logger.error(f"Logout failed: {e}")
            return False

    def _human_like_click(
        self,
        element: Locator,
        min_delay: float = 0.05,
        max_delay: float = 0.3
    ) -> None:
        """Simulate human-like clicking.

        Args:
            element: Locator to click
            min_delay: Minimum delay
            max_delay: Maximum delay
        """
        element.hover()
        time.sleep(random.uniform(min_delay, max_delay))
        element.click()
        time.sleep(random.uniform(min_delay / 2, max_delay / 2))
