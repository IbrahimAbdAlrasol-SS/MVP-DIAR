"""
Human Behavior Simulator - Makes automation look like a real person.

This module solves the #1 detection vector: robotic input patterns.
Instagram tracks typing speed, mouse movement curves, scroll behavior,
and timing between actions. This module randomizes all of them.
"""

import asyncio
import math
import random
import time
import json
from pathlib import Path

from playwright.sync_api import Page
from loguru import logger


BASE_DIR = Path(__file__).resolve().parent.parent


def load_settings() -> dict:
    settings_path = BASE_DIR / "config" / "settings.json"
    with open(settings_path, "r", encoding="utf-8") as f:
        return json.load(f)


def human_type(page: Page, selector: str, text: str):
    """
    Type text character-by-character with human-like timing.

    Includes:
    - Random delay between keystrokes (50-200ms gaussian)
    - Occasional typos that get corrected (3% probability)
    - Brief pauses at word boundaries
    """
    settings = load_settings()
    typing_cfg = settings.get("typing", {})
    min_delay = typing_cfg.get("min_delay_ms", 50) / 1000
    max_delay = typing_cfg.get("max_delay_ms", 200) / 1000
    mistake_prob = typing_cfg.get("mistake_probability", 0.03)

    element = page.locator(selector)
    element.click()
    random_pause(0.3, 0.8)  # Brief pause after clicking, like a human focusing

    for i, char in enumerate(text):
        # Simulate occasional typo
        if random.random() < mistake_prob and char.isalpha():
            wrong_char = random.choice("abcdefghijklmnopqrstuvwxyz")
            page.keyboard.type(wrong_char, delay=random.randint(30, 80))
            random_pause(0.1, 0.3)
            page.keyboard.press("Backspace")
            random_pause(0.05, 0.15)

        # Type the correct character
        delay_ms = int(_gaussian_delay(min_delay, max_delay) * 1000)
        page.keyboard.type(char, delay=delay_ms)

        # Pause slightly longer at spaces (word boundaries)
        if char == " ":
            random_pause(0.05, 0.2)

    logger.debug(f"Typed {len(text)} chars with human timing.")


def human_click(page: Page, selector: str):
    """
    Click an element with human-like mouse movement.

    Instead of teleporting the cursor (instant click), this:
    1. Finds the element's bounding box
    2. Adds slight random offset within the element
    3. Clicks with a small random delay
    """
    element = page.locator(selector)
    box = element.bounding_box()

    if box:
        # Click at a random point within the element, not dead center
        x = box["x"] + box["width"] * random.uniform(0.2, 0.8)
        y = box["y"] + box["height"] * random.uniform(0.2, 0.8)
        page.mouse.click(x, y, delay=random.randint(50, 150))
    else:
        element.click()

    logger.debug(f"Human-clicked: {selector}")


def random_pause(min_sec: float = 1.0, max_sec: float = 3.0):
    """
    Pause for a random duration using gaussian distribution.

    Gaussian gives more natural-looking delays clustered around the middle,
    unlike uniform random which is equally likely at the extremes.
    """
    delay = _gaussian_delay(min_sec, max_sec)
    time.sleep(delay)


def random_scroll(page: Page, scrolls: int = 0):
    """
    Scroll the page in a human-like way.

    Performs 1-3 random scroll actions with varied distances and pauses.
    Simulates a user casually browsing content before taking action.
    """
    if scrolls == 0:
        scrolls = random.randint(1, 3)

    for _ in range(scrolls):
        distance = random.randint(100, 400)
        page.mouse.wheel(0, distance)
        random_pause(0.5, 2.0)

    logger.debug(f"Scrolled {scrolls} times.")


def simulate_reading(page: Page, min_sec: float = 2.0, max_sec: float = 6.0):
    """
    Simulate a user reading content on the page.

    Combines a pause (reading time) with occasional small scrolls,
    mimicking natural content consumption.
    """
    random_pause(min_sec, max_sec)

    # Sometimes scroll slightly while reading
    if random.random() < 0.4:
        page.mouse.wheel(0, random.randint(50, 150))
        random_pause(0.5, 1.5)

    logger.debug("Simulated reading behavior.")


def _gaussian_delay(min_val: float, max_val: float) -> float:
    """Generate a gaussian-distributed delay clamped to [min_val, max_val]."""
    mean = (min_val + max_val) / 2
    std_dev = (max_val - min_val) / 4
    delay = random.gauss(mean, std_dev)
    return max(min_val, min(max_val, delay))
