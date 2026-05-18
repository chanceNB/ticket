"""Base adapter interface for ticket platforms.

This module defines the abstract base class that all platform adapters
must implement to provide a consistent interface for ticket purchasing.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class PlatformAdapter(ABC):
    """Abstract base class for platform-specific ticket adapters.

    Provides a unified interface for different ticket platforms (Ctrip, Damai, etc.)
    to handle login, navigation, ticket selection, and order submission.

    Attributes:
        driver: Browser driver instance (Playwright/Selenium)
        config: Platform-specific configuration dictionary
        platform_name: Name of the ticket platform
    """

    def __init__(self, driver: Any, config: Dict[str, Any]):
        """Initialize the platform adapter.

        Args:
            driver: Browser driver instance
            config: Platform configuration dictionary
        """
        self.driver = driver
        self.config = config
        self.platform_name = config.get('platform_name', 'unknown')

    @abstractmethod
    def login(self) -> bool:
        """Perform platform login.

        Returns:
            True if login successful, False otherwise
        """
        pass

    @abstractmethod
    def navigate_to_event(self, event_url: str) -> bool:
        """Navigate to the event/ticket page.

        Args:
            event_url: URL of the event page

        Returns:
            True if navigation successful
        """
        pass

    @abstractmethod
    def select_date(self, date_priority: List[int]) -> bool:
        """Select performance date by priority list.

        Args:
            date_priority: List of 1-based date indices in priority order

        Returns:
            True if a date was selected
        """
        pass

    @abstractmethod
    def select_session(self, session_priority: List[int]) -> bool:
        """Select performance session by priority list.

        Args:
            session_priority: List of 1-based session indices in priority order

        Returns:
            True if a session was selected
        """
        pass

    @abstractmethod
    def select_price(self, price_priority: List[int]) -> bool:
        """Select ticket price tier by priority list.

        Args:
            price_priority: List of 1-based price indices in priority order

        Returns:
            True if a price tier was selected
        """
        pass

    @abstractmethod
    def set_ticket_count(self, count: int) -> bool:
        """Set the number of tickets to purchase.

        Args:
            count: Number of tickets

        Returns:
            True if count was set successfully
        """
        pass

    @abstractmethod
    def select_viewers(self, viewer_indices: List[int]) -> bool:
        """Select viewers/attendees for the order.

        Args:
            viewer_indices: List of 1-based viewer indices to select

        Returns:
            True if viewers were selected
        """
        pass

    @abstractmethod
    def submit_order(self) -> bool:
        """Submit the ticket order.

        Returns:
            True if order was submitted successfully
        """
        pass

    @abstractmethod
    def check_order_success(self) -> bool:
        """Check if order was created successfully.

        Returns:
            True if order creation confirmed
        """
        pass

    def execute(self, account_id: str, task_config: Dict[str, Any]) -> bool:
        """Execute the complete ticket purchasing workflow.

        This is a convenience method that orchestrates the entire
        ticket buying process from login to order submission.

        Args:
            account_id: Account identifier
            task_config: Task configuration with ticket preferences

        Returns:
            True if the entire workflow completed successfully
        """
        raise NotImplementedError("Subclasses must implement execute()")
