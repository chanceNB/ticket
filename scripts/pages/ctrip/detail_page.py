"""Ctrip ticket detail page object."""

import time
import random
import logging
from typing import List, Dict, Any, Optional
from playwright.sync_api import Page, Locator

from scripts.pages.base_page import BasePage

logger = logging.getLogger(__name__)


class CtripDetailPage(BasePage):
    """Ctrip performance/ticket detail page object.

    Handles ticket selection workflow including date, session,
    and price selection on Ctrip performance detail pages.
    """

    def __init__(self, page: Page, config: Dict[str, Any]):
        """Initialize Ctrip detail page.

        Args:
            page: Playwright Page instance
            config: Configuration with selectors and ticket preferences
        """
        super().__init__(page, config)
        self.selectors.update({
            'date_list': config.get('selectors', {}).get('date_list', '.date-item, .performance-date, [class*="date"]'),
            'date_active': config.get('selectors', {}).get('date_active', '.date-item.active, .performance-date.active'),
            'session_list': config.get('selectors', {}).get('session_list', '.session-item, .showtime-item, [class*="session"]'),
            'price_list': config.get('selectors', {}).get('price_list', '.price-item, .price-option, [class*="price"]'),
            'buy_button': config.get('selectors', {}).get('buy_button', '.buy-btn, .btn-buy, [class*="buy"]'),
            'viewer_list': config.get('selectors', {}).get('viewer_list', '.viewer-item, .member-item, [class*="viewer"]'),
            'viewer_checkbox': config.get('selectors', {}).get('viewer_checkbox', '.viewer-checkbox, [class*="checkbox"]'),
            'submit_button': config.get('selectors', {}).get('submit_button', '.submit-btn, .order-submit, [class*="submit"]'),
            'agreement_checkbox': config.get('selectors', {}).get('agreement_checkbox', '.agreement-checkbox, .terms-checkbox'),
            'captcha_popup': config.get('selectors', {}).get('captcha_popup', '.captcha-popup, .captcha-container'),
            'sold_out_indicator': config.get('selectors', {}).get('sold_out_indicator', '.sold-out, .out-of-stock'),
        })

    def navigate(self, url: str) -> None:
        """Navigate to performance detail page.

        Args:
            url: Performance detail page URL

        Raises:
            Exception: If blocked by risk control
        """
        logger.info(f"Navigating to detail page: {url}")
        self.page.goto(url)
        self.wait_for_navigation()

        if self._is_blocked():
            self.screenshot('blocked_by_risk_control')
            raise Exception("Blocked by risk control, captcha required")

        logger.info("Detail page loaded successfully")

    def _is_blocked(self) -> bool:
        """Check if page is blocked by risk control.

        Returns:
            True if blocked (captcha shown)
        """
        if 'captcha' in self.page.url.lower():
            logger.warning("Captcha detected in URL")
            return True

        if self.is_visible(self.selectors['captcha_popup'], timeout=2000):
            logger.warning("Captcha popup detected")
            return True

        blocked_keywords = ['访问过多', '风险', 'captcha', 'verify', '验证码']
        page_text = self.page.content().lower()

        for keyword in blocked_keywords:
            if keyword in page_text:
                logger.warning(f"Blocked content detected: {keyword}")
                return True

        return False

    def get_available_dates(self) -> List[Dict[str, Any]]:
        """Get list of available performance dates.

        Returns:
            List of date items with index, availability, and text
        """
        dates: List[Dict[str, Any]] = []
        elements = self.find_all(self.selectors['date_list'], timeout=5000)

        for i, element in enumerate(elements):
            try:
                element_class = element.get_attribute('class') or ''
                is_available = (
                    'disabled' not in element_class.lower() and
                    'sold-out' not in element_class.lower() and
                    element.locator(self.selectors['sold_out_indicator']).count() == 0
                )

                dates.append({
                    'index': i,
                    'available': is_available,
                    'text': element.inner_text().strip(),
                    'class': element_class,
                })

            except Exception as e:
                logger.debug(f"Failed to parse date element {i}: {e}")

        logger.info(f"Found {len(dates)} dates, {sum(1 for d in dates if d['available'])} available")
        return dates

    def select_date(self, priority: List[int], auto_fallback: bool = True) -> bool:
        """Select date by priority list.

        Args:
            priority: List of 1-based indices in priority order
            auto_fallback: Auto select first available if priority not found

        Returns:
            True if date selected successfully
        """
        logger.info(f"Selecting date with priority: {priority}")

        dates = self.get_available_dates()
        if not dates:
            logger.warning("No dates found on page")
            return False

        for idx in priority:
            if 1 <= idx <= len(dates) and dates[idx - 1]['available']:
                try:
                    element = self.page.locator(self.selectors['date_list']).nth(idx - 1)
                    self._human_like_click(element)
                    time.sleep(random.uniform(0.5, 1.0))
                    logger.info(f"Selected date at index {idx}")
                    return True
                except Exception as e:
                    logger.error(f"Failed to click date {idx}: {e}")

        if auto_fallback:
            for i, date_info in enumerate(dates):
                if date_info['available']:
                    try:
                        element = self.page.locator(self.selectors['date_list']).nth(i)
                        self._human_like_click(element)
                        time.sleep(random.uniform(0.5, 1.0))
                        logger.info(f"Auto-selected fallback date at index {i + 1}")
                        return True
                    except Exception as e:
                        logger.error(f"Failed to click fallback date {i}: {e}")

        logger.warning("No available date to select")
        return False

    def get_available_sessions(self) -> List[Dict[str, Any]]:
        """Get list of available performance sessions.

        Returns:
            List of session items with index, availability, and text
        """
        sessions: List[Dict[str, Any]] = []
        elements = self.find_all(self.selectors['session_list'], timeout=5000)

        for i, element in enumerate(elements):
            try:
                text = element.inner_text().strip()
                element_class = element.get_attribute('class') or ''

                is_available = (
                    'disabled' not in element_class.lower() and
                    'sold-out' not in element_class.lower() and
                    '售罄' not in text and
                    element.locator(self.selectors['sold_out_indicator']).count() == 0
                )

                sessions.append({
                    'index': i,
                    'available': is_available,
                    'text': text,
                    'class': element_class,
                })

            except Exception as e:
                logger.debug(f"Failed to parse session element {i}: {e}")

        logger.info(f"Found {len(sessions)} sessions, {sum(1 for s in sessions if s['available'])} available")
        return sessions

    def select_session(self, priority: List[int], auto_fallback: bool = True) -> bool:
        """Select session by priority list.

        Args:
            priority: List of 1-based indices in priority order
            auto_fallback: Auto select first available if priority not found

        Returns:
            True if session selected successfully
        """
        logger.info(f"Selecting session with priority: {priority}")

        sessions = self.get_available_sessions()
        if not sessions:
            logger.warning("No sessions found on page")
            return False

        for idx in priority:
            if 1 <= idx <= len(sessions) and sessions[idx - 1]['available']:
                try:
                    element = self.page.locator(self.selectors['session_list']).nth(idx - 1)
                    self._human_like_click(element)
                    time.sleep(random.uniform(0.3, 0.8))
                    logger.info(f"Selected session at index {idx}")
                    return True
                except Exception as e:
                    logger.error(f"Failed to click session {idx}: {e}")

        if auto_fallback:
            for i, session_info in enumerate(sessions):
                if session_info['available']:
                    try:
                        element = self.page.locator(self.selectors['session_list']).nth(i)
                        self._human_like_click(element)
                        time.sleep(random.uniform(0.3, 0.8))
                        logger.info(f"Auto-selected fallback session at index {i + 1}")
                        return True
                    except Exception as e:
                        logger.error(f"Failed to click fallback session {i}: {e}")

        logger.warning("No available session to select")
        return False

    def get_available_prices(self) -> List[Dict[str, Any]]:
        """Get list of available ticket prices.

        Returns:
            List of price items with index, availability, and text
        """
        prices: List[Dict[str, Any]] = []
        elements = self.find_all(self.selectors['price_list'], timeout=5000)

        for i, element in enumerate(elements):
            try:
                text = element.inner_text().strip()
                element_class = element.get_attribute('class') or ''

                is_sold_out = (
                    'sold-out' in element_class.lower() or
                    'disabled' in element_class.lower() or
                    '售罄' in text or
                    element.locator(self.selectors['sold_out_indicator']).count() > 0
                )

                prices.append({
                    'index': i,
                    'available': not is_sold_out,
                    'text': text,
                    'class': element_class,
                })

            except Exception as e:
                logger.debug(f"Failed to parse price element {i}: {e}")

        logger.info(f"Found {len(prices)} prices, {sum(1 for p in prices if p['available'])} available")
        return prices

    def select_price(self, priority: List[int], auto_fallback: bool = True) -> bool:
        """Select ticket price by priority list.

        Args:
            priority: List of 1-based indices in priority order
            auto_fallback: Auto select first available if priority not found

        Returns:
            True if price selected successfully
        """
        logger.info(f"Selecting price with priority: {priority}")

        prices = self.get_available_prices()
        if not prices:
            logger.warning("No prices found on page")
            return False

        for idx in priority:
            if 1 <= idx <= len(prices) and prices[idx - 1]['available']:
                try:
                    element = self.page.locator(self.selectors['price_list']).nth(idx - 1)
                    self._human_like_click(element)
                    time.sleep(random.uniform(0.3, 0.8))
                    logger.info(f"Selected price at index {idx}")
                    return True
                except Exception as e:
                    logger.error(f"Failed to click price {idx}: {e}")

        if auto_fallback:
            for i, price_info in enumerate(prices):
                if price_info['available']:
                    try:
                        element = self.page.locator(self.selectors['price_list']).nth(i)
                        self._human_like_click(element)
                        time.sleep(random.uniform(0.3, 0.8))
                        logger.info(f"Auto-selected fallback price at index {i + 1}")
                        return True
                    except Exception as e:
                        logger.error(f"Failed to click fallback price {i}: {e}")

        logger.warning("No available price to select")
        return False

    def click_buy(self, wait_after: float = 1.0) -> bool:
        """Click the buy/submit button.

        Args:
            wait_after: Time to wait after click in seconds

        Returns:
            True if button clicked
        """
        logger.info("Clicking buy button")
        result = self.click(self.selectors['buy_button'], human_like=True)

        if result and wait_after > 0:
            time.sleep(wait_after)

        return result

    def select_viewers(self, viewer_indices: List[int], max_viewers: int = 4) -> bool:
        """Select viewers/attendees for the order.

        Args:
            viewer_indices: List of 1-based viewer indices to select
            max_viewers: Maximum number of viewers allowed

        Returns:
            True if viewers selected successfully
        """
        if not viewer_indices:
            logger.debug("No viewers specified to select")
            return True

        logger.info(f"Selecting viewers: {viewer_indices}")

        limit = min(len(viewer_indices), max_viewers)
        selected = 0

        for i, idx in enumerate(viewer_indices[:limit], 1):
            try:
                selector = f"{self.selectors['viewer_list']}:nth-child({idx})"
                element = self.find(selector)

                if element and element.is_enabled():
                    self._human_like_click(element)
                    time.sleep(random.uniform(0.1, 0.3))
                    selected += 1
                else:
                    logger.warning(f"Viewer {idx} not selectable")

            except Exception as e:
                logger.error(f"Failed to select viewer {idx}: {e}")

        logger.info(f"Selected {selected} viewers")
        return selected > 0 or len(viewer_indices) == 0

    def check_agreement(self) -> bool:
        """Check the terms/agreement checkbox if present.

        Returns:
            True if checked or not present
        """
        element = self.find(self.selectors['agreement_checkbox'], timeout=2000)

        if element:
            try:
                if not element.is_checked():
                    self._human_like_click(element)
                    logger.info("Agreement checkbox checked")
                    time.sleep(0.3)
                return True
            except Exception as e:
                logger.error(f"Failed to check agreement: {e}")
                return False

        logger.debug("No agreement checkbox found")
        return True

    def submit_order(self) -> bool:
        """Submit the ticket order.

        Returns:
            True if submit button clicked
        """
        logger.info("Submitting order")

        if not self.check_agreement():
            logger.warning("Agreement checkbox not checked")

        result = self.click(self.selectors['submit_button'], human_like=True)

        if result:
            time.sleep(random.uniform(1.5, 2.5))
            logger.info("Order submitted")

        return result

    def get_page_state(self) -> Dict[str, Any]:
        """Get current page state for monitoring.

        Returns:
            Dictionary with current selections and availability
        """
        return {
            'url': self.get_url(),
            'dates': self.get_available_dates(),
            'sessions': self.get_available_sessions(),
            'prices': self.get_available_prices(),
            'is_blocked': self._is_blocked(),
        }

    def _human_like_click(
        self,
        element: Locator,
        min_delay: float = 0.05,
        max_delay: float = 0.3
    ) -> None:
        """Simulate human-like clicking behavior.

        Args:
            element: Locator to click
            min_delay: Minimum delay
            max_delay: Maximum delay
        """
        element.hover()
        time.sleep(random.uniform(min_delay, max_delay))
        element.click()
        time.sleep(random.uniform(min_delay / 2, max_delay / 2))
