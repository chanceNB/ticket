"""Human behavior simulation for anti-detection.

This module simulates human-like interactions including mouse movements,
clicking patterns, and timing to evade bot detection systems.
"""

import random
import math
import time
from typing import List, Tuple, Optional
from dataclasses import dataclass

from playwright.sync_api import Page, Locator


@dataclass
class TrajectoryConfig:
    """Configuration for mouse trajectory generation."""
    base_speed: float = 1.0  # Base movement speed multiplier
    noise_amplitude: float = 2.0  # Random jitter amplitude
    curve_intensity: float = 50.0  # Bezier curve control point offset
    min_steps: int = 10  # Minimum steps for short movements


class BehaviorSimulator:
    """Simulates human-like behavior for anti-detection.

    This class generates realistic mouse trajectories, timing patterns,
    and interaction behaviors to mimic genuine user actions.
    """

    def __init__(self, page: Page, config: Optional[TrajectoryConfig] = None):
        """Initialize the behavior simulator.

        Args:
            page: Playwright page instance.
            config: Optional trajectory configuration.
        """
        self.page = page
        self.config = config or TrajectoryConfig()
        self._last_mouse_pos: Optional[Tuple[float, float]] = None

    def click_element(
        self,
        element: Locator,
        human_like: bool = True,
        random_offset: bool = True
    ) -> bool:
        """Click an element with human-like behavior.

        Args:
            element: Playwright locator for the target element.
            human_like: Whether to use human-like movement and timing.
            random_offset: Whether to click at a random position within the element.

        Returns:
            True if the click was successful, False otherwise.
        """
        try:
            box = element.bounding_box()
            if not box:
                element.click()
                return True

            if random_offset:
                target_x = box['x'] + box['width'] * random.uniform(0.3, 0.7)
                target_y = box['y'] + box['height'] * random.uniform(0.3, 0.7)
            else:
                target_x = box['x'] + box['width'] / 2
                target_y = box['y'] + box['height'] / 2

            if human_like:
                self.move_to(target_x, target_y)
                time.sleep(random.uniform(0.05, 0.2))
                self.page.mouse.down()
                time.sleep(random.uniform(0.03, 0.08))
                self.page.mouse.up()
                time.sleep(random.uniform(0.05, 0.15))
            else:
                element.click()

            self._last_mouse_pos = (target_x, target_y)
            return True

        except Exception:
            return False

    def move_to(self, target_x: float, target_y: float) -> None:
        """Move mouse to target position with human-like trajectory.

        Args:
            target_x: Target X coordinate.
            target_y: Target Y coordinate.
        """
        start_x, start_y = self._get_starting_position()

        trajectory = self._generate_human_trajectory(
            start_x, start_y, target_x, target_y
        )

        for point in trajectory:
            self.page.mouse.move(point[0], point[1])
            delay = random.uniform(0.01, 0.03) * self.config.base_speed
            time.sleep(delay)

        self._last_mouse_pos = (target_x, target_y)

    def _get_starting_position(self) -> Tuple[float, float]:
        """Get the starting position for mouse movement.

        Returns:
            Tuple of (x, y) coordinates.
        """
        if self._last_mouse_pos:
            return self._last_mouse_pos

        viewport = self.page.viewport_size
        if viewport:
            return (
                viewport['width'] * random.uniform(0.4, 0.6),
                viewport['height'] * random.uniform(0.4, 0.6)
            )

        return (960.0, 540.0)

    def _generate_human_trajectory(
        self,
        start_x: float,
        start_y: float,
        end_x: float,
        end_y: float
    ) -> List[Tuple[float, float]]:
        """Generate a human-like mouse trajectory using Bezier curves.

        The trajectory simulates natural hand movement with slight curves
        and micro-jitters typical of human mouse control.

        Args:
            start_x: Starting X coordinate.
            start_y: Starting Y coordinate.
            end_x: Target X coordinate.
            end_y: Target Y coordinate.

        Returns:
            List of (x, y) coordinate tuples forming the trajectory.
        """
        distance = math.sqrt((end_x - start_x)**2 + (end_y - start_y)**2)
        steps = max(
            self.config.min_steps,
            int(distance / (10 * self.config.base_speed))
        )

        # Add curve variation
        mid_x = (start_x + end_x) / 2 + random.uniform(
            -self.config.curve_intensity,
            self.config.curve_intensity
        )
        mid_y = (start_y + end_y) / 2 + random.uniform(
            -self.config.curve_intensity,
            self.config.curve_intensity
        )

        trajectory: List[Tuple[float, float]] = []

        for t in [i / steps for i in range(steps + 1)]:
            # Quadratic Bezier curve
            inv_t = 1 - t
            x = inv_t**2 * start_x + 2 * inv_t * t * mid_x + t**2 * end_x
            y = inv_t**2 * start_y + 2 * inv_t * t * mid_y + t**2 * end_y

            # Add noise
            noise_x = random.uniform(
                -self.config.noise_amplitude,
                self.config.noise_amplitude
            )
            noise_y = random.uniform(
                -self.config.noise_amplitude,
                self.config.noise_amplitude
            )

            trajectory.append((x + noise_x, y + noise_y))

        return trajectory

    def simulate_reading_time(self, base_time: float = 1.0) -> None:
        """Simulate reading/thinking time.

        Args:
            base_time: Base time in seconds. Actual time varies randomly.
        """
        variation = random.uniform(0.7, 1.5)
        time.sleep(base_time * variation)

    def random_scroll(
        self,
        direction: str = 'down',
        min_amount: int = 100,
        max_amount: int = 500
    ) -> None:
        """Perform a random scroll action.

        Args:
            direction: Scroll direction ('up' or 'down').
            min_amount: Minimum scroll amount in pixels.
            max_amount: Maximum scroll amount in pixels.
        """
        scroll_amount = random.randint(min_amount, max_amount)
        if direction == 'up':
            scroll_amount = -scroll_amount

        self.page.mouse.wheel(0, scroll_amount)
        time.sleep(random.uniform(0.2, 0.5))

    def natural_scroll_sequence(
        self,
        total_scroll: int,
        step_range: Tuple[int, int] = (150, 300)
    ) -> None:
        """Perform a natural scrolling sequence.

        Simulates human scrolling behavior with pauses and varying amounts.

        Args:
            total_scroll: Total pixels to scroll.
            step_range: Range of pixels per scroll step.
        """
        remaining = total_scroll

        while remaining > 0:
            step = min(random.randint(*step_range), remaining)
            self.random_scroll('down', step, step)
            remaining -= step

            if remaining > 0:
                pause = random.uniform(0.3, 1.0)
                time.sleep(pause)

    def simulate_hover_and_click(
        self,
        element: Locator,
        hover_time: Tuple[float, float] = (0.3, 0.8)
    ) -> bool:
        """Simulate hovering over an element before clicking.

        Args:
            element: Target element to click.
            hover_time: Range of hover time in seconds (min, max).

        Returns:
            True if successful, False otherwise.
        """
        try:
            box = element.bounding_box()
            if not box:
                element.click()
                return True

            target_x = box['x'] + box['width'] / 2
            target_y = box['y'] + box['height'] / 2

            # Move to element
            self.move_to(target_x, target_y)

            # Hover pause
            time.sleep(random.uniform(*hover_time))

            # Click
            self.page.mouse.down()
            time.sleep(random.uniform(0.03, 0.08))
            self.page.mouse.up()

            return True

        except Exception:
            return False

    def simulate_typing(
        self,
        element: Locator,
        text: str,
        base_delay: Tuple[float, float] = (0.05, 0.15)
    ) -> bool:
        """Simulate human typing behavior.

        Args:
            element: Input element to type into.
            text: Text to type.
            base_delay: Range of delay between keystrokes (min, max).

        Returns:
            True if successful, False otherwise.
        """
        try:
            element.click()
            time.sleep(0.1)

            for char in text:
                element.press(char)
                delay = random.uniform(*base_delay)

                # Occasionally pause longer (thinking)
                if random.random() < 0.05:
                    delay += random.uniform(0.2, 0.5)

                time.sleep(delay)

            return True

        except Exception:
            return False
