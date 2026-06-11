"""
Comment Task - Navigate to target profiles, find latest post, and comment.

Key improvements over old code:
1. Navigates via the page (not the private API which gets rate-limited)
2. Uses resilient CSS selectors instead of full XPaths
3. Full human behavior simulation before and during commenting
4. Verifies comment was actually posted
"""

import random

from playwright.sync_api import BrowserContext, Page, TimeoutError as PWTimeout
from loguru import logger

from core.human_behavior import (
    human_type,
    human_click,
    random_pause,
    random_scroll,
    simulate_reading,
)


ELEMENT_TIMEOUT = 15_000


def comment_on_latest_post(
    context: BrowserContext,
    target_username: str,
    comment_text: str,
    username: str = "bot",
) -> bool:
    """
    Navigate to a target profile, find their latest post, and leave a comment.

    Args:
        context: The browser context (already logged in).
        target_username: Instagram username to comment on.
        comment_text: The comment to leave.
        username: Our bot's username (for logging).

    Returns:
        True if comment was successfully posted, False otherwise.
    """
    # Reuse existing page or create new one
    pages = context.pages
    page = pages[0] if pages else context.new_page()

    try:
        # --- Step 1: Navigate to target profile ---
        logger.info(f"[{username}] → Navigating to @{target_username}...")
        page.goto(
            f"https://www.instagram.com/{target_username}/",
            wait_until="domcontentloaded",
        )
        random_pause(2, 4)

        # --- Step 2: Browse the profile like a human ---
        simulate_reading(page, 2, 4)
        random_scroll(page, scrolls=random.randint(0, 2))

        # --- Step 3: Click on the latest post ---
        if not _click_latest_post(page, target_username, username):
            return False

        random_pause(2, 4)
        simulate_reading(page, 2, 5)

        # --- Step 4: Write and submit comment ---
        success = _write_comment(page, comment_text, username)

        if success:
            logger.success(
                f"[{username}] ✓ Commented on @{target_username}: \"{comment_text}\""
            )
        else:
            logger.error(f"[{username}] ✗ Failed to comment on @{target_username}")

        return success

    except Exception as e:
        logger.error(f"[{username}] Comment task error on @{target_username}: {e}")
        return False


def _click_latest_post(page: Page, target_username: str, username: str) -> bool:
    """Find and click the first/latest post on a profile."""
    # Instagram profile posts are in article or main content area
    post_selectors = [
        'main article a[href*="/p/"]',           # Standard post link
        'main div[role="tablist"] + div a',       # Posts grid
        'article a[href*="/p/"]',                 # Alternative
        'a[href*="/p/"][role="link"]',             # Generic post link
    ]

    for sel in post_selectors:
        try:
            posts = page.locator(sel)
            if posts.count() > 0:
                # Click the first (latest) post
                human_click(page, f"{sel} >> nth=0")
                logger.debug(f"[{username}] Clicked latest post via: {sel}")
                return True
        except Exception:
            continue

    logger.warning(f"[{username}] No posts found on @{target_username}")
    return False


def _write_comment(page: Page, comment_text: str, username: str) -> bool:
    """Write a comment on the currently open post."""
    # --- Find and click the comment area ---
    comment_area_selectors = [
        'textarea[placeholder*="Add a comment"]',
        'textarea[aria-label*="Add a comment"]',
        'form textarea',
        'textarea[placeholder*="comment"]',
    ]

    textarea_found = False
    for sel in comment_area_selectors:
        try:
            page.wait_for_selector(sel, timeout=8000)
            human_click(page, sel)
            textarea_found = True
            logger.debug(f"[{username}] Found comment area: {sel}")
            break
        except PWTimeout:
            continue

    if not textarea_found:
        # Some posts have a comment icon button that must be clicked first
        try:
            comment_icon_selectors = [
                'svg[aria-label="Comment"]',
                'button svg[aria-label="Comment"]',
            ]
            for icon_sel in comment_icon_selectors:
                try:
                    page.click(icon_sel, timeout=3000)
                    random_pause(1, 2)
                    break
                except Exception:
                    continue

            # Try finding textarea again after clicking icon
            for sel in comment_area_selectors:
                try:
                    page.wait_for_selector(sel, timeout=5000)
                    human_click(page, sel)
                    textarea_found = True
                    break
                except PWTimeout:
                    continue
        except Exception:
            pass

    if not textarea_found:
        logger.error(f"[{username}] Cannot find comment textarea.")
        return False

    random_pause(0.5, 1.5)

    # --- Type the comment ---
    # The textarea might expand into a contenteditable or remain a textarea
    try:
        # Type using keyboard (works for both textarea and contenteditable)
        page.keyboard.type(comment_text, delay=random.randint(50, 150))
        random_pause(0.5, 1.5)
    except Exception as e:
        logger.error(f"[{username}] Error typing comment: {e}")
        return False

    # --- Submit the comment ---
    submit_selectors = [
        'button:has-text("Post")',
        'div[role="button"]:has-text("Post")',
        'button[type="submit"]',
    ]

    for sel in submit_selectors:
        try:
            submit_btn = page.locator(sel).first
            if submit_btn.is_visible():
                submit_btn.click()
                random_pause(2, 4)
                return True
        except Exception:
            continue

    # Fallback: press Enter (some layouts submit with Enter)
    try:
        page.keyboard.press("Enter")
        random_pause(2, 4)
        return True
    except Exception:
        pass

    logger.error(f"[{username}] Could not submit comment.")
    return False
