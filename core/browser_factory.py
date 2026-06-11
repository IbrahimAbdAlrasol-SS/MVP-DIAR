"""
Browser Factory - Creates stealth Playwright browsers with anti-detection.

Replaces the old `webdriver.Chrome()` with a fully configured Playwright
Chromium instance that passes Instagram's bot detection checks.
"""

import json
from pathlib import Path
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
from playwright_stealth import stealth_sync
from loguru import logger


# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)


def load_settings() -> dict:
    """Load settings from config/settings.json."""
    settings_path = BASE_DIR / "config" / "settings.json"
    with open(settings_path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_browser_context(
    playwright,
    username: str,
    proxy: dict | None = None,
) -> tuple[Browser, BrowserContext]:
    """
    Create a Playwright Chromium browser + context with stealth and optional proxy.

    Args:
        playwright: The Playwright instance from sync_playwright().
        username: Account username, used for session file naming.
        proxy: Optional proxy dict, e.g. {"server": "http://ip:port", "username": "u", "password": "p"}

    Returns:
        Tuple of (Browser, BrowserContext)
    """
    settings = load_settings()
    browser_cfg = settings.get("browser", {})

    # --- Launch browser ---
    launch_args = {
        "headless": browser_cfg.get("headless", False),
        "slow_mo": browser_cfg.get("slow_mo", 50),
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
        ],
    }

    if proxy:
        launch_args["proxy"] = proxy

    browser = playwright.chromium.launch(**launch_args)

    # --- Create or restore context ---
    session_file = SESSIONS_DIR / f"{username}_session.json"
    context_args = {
        "viewport": {"width": 1366, "height": 768},
        "user_agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "locale": "en-US",
        "timezone_id": "America/New_York",
    }

    if session_file.exists():
        logger.info(f"[{username}] Restoring saved session...")
        context_args["storage_state"] = str(session_file)

    context = browser.new_context(**context_args)

    # --- Apply stealth to every new page ---
    context.on("page", lambda page: _apply_stealth(page))

    logger.success(f"[{username}] Browser context created.")
    return browser, context


def _apply_stealth(page: Page):
    """Apply stealth patches to a page to hide automation signals."""
    stealth_sync(page)


def save_session(context: BrowserContext, username: str):
    """Save the browser context state (cookies, localStorage) to disk."""
    session_file = SESSIONS_DIR / f"{username}_session.json"
    context.storage_state(path=str(session_file))
    logger.info(f"[{username}] Session saved to {session_file.name}")
