"""Ctrip platform adapter for ticket purchasing.

This module implements the PlatformAdapter interface for Ctrip (携程)
to handle login, event navigation, ticket selection, and order submission.
"""

import os
import time
import random
import logging
from typing import Dict, Any, List, Optional
from playwright.sync_api import Page

from scripts.platform_adapters.base_adapter import PlatformAdapter
from scripts.pages.ctrip.login_page import CtripLoginPage
from scripts.pages.ctrip.detail_page import CtripDetailPage

logger = logging.getLogger(__name__)


class CtripAdapter(PlatformAdapter):
    """Ctrip ticket platform adapter.

    Implements the complete ticket purchasing workflow for Ctrip including
    QR code login, event navigation, date/session/price selection, and order submission.

    Attributes:
        login_page: CtripLoginPage instance for authentication
        detail_page: CtripDetailPage instance for ticket selection
        cookie_file: Path to cookie storage file
    """

    def __init__(self, driver: Page, config: Dict[str, Any]):
        """Initialize Ctrip adapter.

        Args:
            driver: Playwright Page instance
            config: Platform configuration dictionary
        """
        super().__init__(driver, config)
        self.login_page = CtripLoginPage(driver, config)
        self.detail_page = CtripDetailPage(driver, config)
        self.cookie_file = self._get_cookie_path(config.get('account_id', 'default'))

    def _get_cookie_path(self, account_id: str) -> str:
        """Get cookie file path for account.

        Args:
            account_id: Account identifier

        Returns:
            Path to cookie file
        """
        return f"cookies/ctrip_{account_id}.pkl"

    def login(self) -> bool:
        """Perform Ctrip login.

        Attempts to load existing cookies first, then falls back to QR code login.

        Returns:
            True if login successful
        """
        logger.info("Starting Ctrip login process")

        # Try loading existing cookies
        if os.path.exists(self.cookie_file):
            logger.info(f"Attempting cookie login from {self.cookie_file}")
            if self.login_page.load_cookies(self.cookie_file):
                # Verify login by navigating to account page
                self.driver.goto('https://my.ctrip.com/')
                if 'login' not in self.driver.url:
                    logger.info("Cookie login successful")
                    return True
                logger.warning("Cookie login failed, trying QR login")

        # QR code login
        self.login_page.navigate()
        if self.login_page.login_by_qr():
            # Save cookies for future use
            os.makedirs('cookies', exist_ok=True)
            self.login_page.save_cookies(self.cookie_file)
            logger.info("QR login successful, cookies saved")
            return True

        logger.error("Ctrip login failed")
        return False

    def navigate_to_event(self, event_url: str) -> bool:
        """Navigate to event detail page.

        Args:
            event_url: URL of the event page

        Returns:
            True if navigation successful
        """
        try:
            self.detail_page.navigate(event_url)
            return True
        except Exception as e:
            logger.error(f"Failed to navigate to event: {e}")
            if self._handle_captcha():
                # Retry after handling captcha
                return self.navigate_to_event(event_url)
            return False

    def select_date(self, date_priority: List[int]) -> bool:
        """Select performance date.

        Args:
            date_priority: List of date indices in priority order

        Returns:
            True if date selected
        """
        return self.detail_page.select_date(date_priority)

    def select_session(self, session_priority: List[int]) -> bool:
        """Select performance session.

        Args:
            session_priority: List of session indices in priority order

        Returns:
            True if session selected
        """
        return self.detail_page.select_session(session_priority)

    def select_price(self, price_priority: List[int]) -> bool:
        """Select ticket price tier.

        Args:
            price_priority: List of price indices in priority order

        Returns:
            True if price selected
        """
        return self.detail_page.select_price(price_priority)

    def set_ticket_count(self, count: int) -> bool:
        """Set number of tickets (Ctrip typically handles this during price selection).

        Args:
            count: Number of tickets

        Returns:
            True if successful
        """
        # Ctrip usually handles ticket count through price selection
        # This can be extended if specific count adjustment is needed
        logger.debug(f"Ticket count set to {count} (handled via price selection)")
        return True

    def select_viewers(self, viewer_indices: List[int]) -> bool:
        """Select viewers for the order.

        Args:
            viewer_indices: List of viewer indices to select

        Returns:
            True if viewers selected
        """
        return self.detail_page.select_viewers(viewer_indices)

    def submit_order(self) -> bool:
        """Submit the ticket order.

        Returns:
            True if order submitted successfully
        """
        # Click buy button
        if not self.detail_page.click_buy():
            logger.error("Failed to click buy button")
            return False

        # Submit order
        if not self.detail_page.submit_order():
            logger.error("Failed to submit order")
            return False

        logger.info("Order submitted successfully")
        return True

    def check_order_success(self) -> bool:
        """Check if order was created successfully.

        Returns:
            True if order creation confirmed
        """
        url = self.driver.url

        # Check for success indicators in URL
        if 'pay' in url or 'order' in url:
            logger.info("Order success detected via URL")
            return True

        # Check for success messages
        page_content = self.driver.content().lower()
        success_indicators = [
            'order success',
            '订单成功',
            '支付',
            'payment',
            'order confirm'
        ]

        for indicator in success_indicators:
            if indicator in page_content:
                logger.info(f"Order success detected: {indicator}")
                return True

        # Take screenshot for debugging
        self.detail_page.screenshot('order_result')

        return False

    def execute(self, account_id: str, task_config: Dict[str, Any]) -> bool:
        """Execute complete ticket purchasing workflow.

        Args:
            account_id: Account identifier
            task_config: Task configuration with ticket preferences

        Returns:
            True if workflow completed successfully
        """
        try:
            # Login
            if not self.login():
                logger.error("Login failed")
                return False

            # Navigate to event
            event_url = task_config.get('target_url')
            if not event_url:
                logger.error("No target URL specified")
                return False

            if not self.navigate_to_event(event_url):
                logger.error("Navigation failed")
                return False

            # Select date
            date_priority = task_config.get('date', [1])
            if not self.select_date(date_priority):
                logger.error("Date selection failed")
                return False

            # Select session
            session_priority = task_config.get('sess', [1])
            if not self.select_session(session_priority):
                logger.error("Session selection failed")
                return False

            # Select price
            price_priority = task_config.get('price', [1])
            if not self.select_price(price_priority):
                logger.error("Price selection failed")
                return False

            # Select viewers
            viewer_indices = task_config.get('viewer_person', [1])
            if not self.select_viewers(viewer_indices):
                logger.warning("Viewer selection failed, continuing")

            # Submit order
            if not self.submit_order():
                logger.error("Order submission failed")
                return False

            # Check success
            if self.check_order_success():
                logger.info("Ticket purchase successful!")
                # Save screenshot of success
                self.detail_page.screenshot('success')
                return True
            else:
                logger.error("Order success not confirmed")
                return False

        except Exception as e:
            logger.exception(f"Error during ticket purchase: {e}")
            return False

    def _handle_captcha(self) -> bool:
        """Handle captcha challenge if encountered.

        Returns:
            True if captcha handled successfully
        """
        logger.warning("Captcha detected - manual intervention or third-party service required")
        # TODO: Integrate with captcha solver if needed
        # For now, take a screenshot and return False
        self.detail_page.screenshot('captcha_detected')
        return False
