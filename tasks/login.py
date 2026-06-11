"""
Login Task - Smart login with session restoration.

Strategy:
1. Try to restore saved session first (fast, no detection risk)
2. If no session or session expired → perform fresh login with human behavior
3. Save session after successful login for next time

This dramatically reduces login frequency, which is the #1 trigger
for Instagram's "suspicious activity" challenges.
"""

from playwright.sync_api import BrowserContext, Page, TimeoutError as PWTimeout
from loguru import logger

from core.browser_factory import save_session
from core.human_behavior import human_type, human_click, random_pause, simulate_reading
from core.session_manager import has_saved_session


# Maximum time to wait for elements (in milliseconds)
ELEMENT_TIMEOUT = 15_000  # 15 seconds (vs old code's 3600s = 1 hour!)


def smart_login(context: BrowserContext, username: str, password: str) -> bool:
    """
    Perform a smart login: restore session if possible, fresh login otherwise.

    Returns True if login succeeded, False otherwise.
    """
    page = context.new_page()

    # --- Attempt 1: Restore session ---
    if has_saved_session(username):
        logger.info(f"[{username}] Attempting session restore...")
        if _verify_session(page, username):
            return True
        else:
            logger.warning(f"[{username}] Session expired, performing fresh login...")

    # --- Attempt 2: Fresh login ---
    success = _fresh_login(page, username, password)

    if success:
        save_session(context, username)
        logger.success(f"[{username}] Login successful + session saved.")
    else:
        logger.error(f"[{username}] Login FAILED.")

    return success


def _verify_session(page: Page, username: str) -> bool:
    """
    Verify if a saved session is still valid by navigating to Instagram
    and checking if we're already logged in.
    """
    try:
        page.goto("https://www.instagram.com/", wait_until="domcontentloaded")
        random_pause(3, 5)

        # If we see the profile icon or new post button, we're logged in
        logged_in_selectors = [
            'svg[aria-label="New post"]',
            'svg[aria-label="Home"]',
            'a[href*="/direct/inbox/"]',
        ]

        for sel in logged_in_selectors:
            try:
                page.wait_for_selector(sel, timeout=5000)
                logger.success(f"[{username}] Session restored successfully!")
                return True
            except PWTimeout:
                continue

        return False

    except Exception as e:
        logger.warning(f"[{username}] Session verification error: {e}")
        return False


def _fresh_login(page: Page, username: str, password: str) -> bool:
    """
    Perform a fresh login with full human behavior simulation.
    """
    try:
        page.goto("https://www.instagram.com/accounts/login/", wait_until="domcontentloaded")

        # Wait for login form
        page.wait_for_selector('input[type="text"]', state="visible", timeout=ELEMENT_TIMEOUT)
        random_pause(1, 3)

        # --- Simulate reading the page ---
        simulate_reading(page, 1, 3)

        # --- Type username (human-like) ---
        human_type(page, 'input[type="text"]', username)
        random_pause(0.5, 1.5)

        # --- Type password (human-like) ---
        human_type(page, 'input[name="password"]', password)
        random_pause(0.5, 2.0)

        # --- Click login button ---
        human_click(page, 'button[type="submit"]')

        # --- Wait for login result ---
        random_pause(3, 6)

        # Check for success indicators
        success_selectors = [
            'svg[aria-label="New post"]',
            'svg[aria-label="Home"]',
            'a[href*="/direct/inbox/"]',
        ]

        for sel in success_selectors:
            try:
                page.wait_for_selector(sel, timeout=ELEMENT_TIMEOUT)
                # Dismiss "Save Login Info" popup if present
                _dismiss_popups(page)
                return True
            except PWTimeout:
                continue

        # Check for error messages
        _check_login_errors(page, username)
        return False

    except Exception as e:
        logger.error(f"[{username}] Login exception: {e}")
        return False


def _dismiss_popups(page: Page):
    """Dismiss common post-login popups (Save Login, Notifications)."""
    popup_buttons = [
        'button:has-text("Save Info")',        # Save login info
        'button:has-text("Not Now")',           # Turn on notifications
        'button:has-text("Cancel")',            # Various dismissals
    ]

    for btn in popup_buttons:
        try:
            page.click(btn, timeout=3000)
            random_pause(1, 2)
        except Exception:
            pass  # Popup not present, continue


def _check_login_errors(page: Page, username: str):
    """Check and log specific login failure reasons."""
    error_selectors = {
        "#slfErrorAlert": "Wrong password or username",
        'p[data-testid="login-error-message"]': "Login error",
        'div[role="alert"]': "Security challenge",
    }

    for sel, desc in error_selectors.items():
        try:
            el = page.query_selector(sel)
            if el:
                text = el.inner_text()
                logger.error(f"[{username}] {desc}: {text}")
                return
        except Exception:
            pass

    logger.warning(f"[{username}] Login failed - unknown reason.")
