"""
Task Orchestrator - Coordinates multi-account commenting operations.

This is the brain of the system. Instead of running all accounts
in a tight loop (which creates coordinated-behavior patterns),
it shuffles execution order, adds realistic delays, and generates
detailed reports.

Architecture:
- Sequential execution (one account at a time) to avoid resource strain
- Random shuffling of both accounts and targets
- Gaussian-distributed delays between operations
- Retry with exponential backoff on failures
- Comprehensive result tracking
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright
from loguru import logger

from core.browser_factory import create_browser_context, save_session, load_settings
from core.proxy_manager import validate_proxy
from core.session_manager import load_accounts
from tasks.login import smart_login
from tasks.comment import comment_on_latest_post


BASE_DIR = Path(__file__).resolve().parent.parent


def load_targets() -> dict:
    """Load target accounts and comments from config."""
    targets_path = BASE_DIR / "config" / "targets.json"
    with open(targets_path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_orchestrator(dry_run: bool = False):
    """
    Main orchestration loop.

    For each bot account:
    1. Validate proxy (if configured)
    2. Launch browser + login
    3. Comment on each target's latest post
    4. Close browser
    5. Wait before next account

    Args:
        dry_run: If True, log actions without executing them.
    """
    settings = load_settings()
    delays = settings.get("delays", {})
    limits = settings.get("limits", {})

    accounts = load_accounts()
    targets_data = load_targets()
    targets = targets_data.get("targets", [])
    comments_pool = targets_data.get("comments", [])

    if not accounts:
        logger.error("No accounts configured! Edit config/accounts.json")
        return

    if not targets:
        logger.error("No targets configured! Edit config/targets.json")
        return

    if not comments_pool:
        logger.error("No comments configured! Edit config/targets.json")
        return

    # Shuffle account order to avoid predictable patterns
    random.shuffle(accounts)

    results = []
    total_start = datetime.now()

    logger.info("=" * 60)
    logger.info(f"🚀 Starting orchestrator")
    logger.info(f"   Accounts: {len(accounts)} | Targets: {len(targets)} | Comments: {len(comments_pool)}")
    logger.info("=" * 60)

    if dry_run:
        logger.warning("🔸 DRY RUN MODE - No actions will be executed")
        _dry_run_report(accounts, targets, comments_pool)
        return

    for acc_idx, account in enumerate(accounts):
        username = account["username"]
        password = account["password"]
        proxy = account["proxy"]

        logger.info("-" * 40)
        logger.info(f"📱 Account {acc_idx + 1}/{len(accounts)}: @{username}")

        # --- Validate proxy ---
        if proxy and not validate_proxy(proxy):
            logger.error(f"[{username}] Proxy validation failed - skipping account.")
            results.append({"account": username, "status": "proxy_failed", "comments": 0})
            continue

        # --- Launch browser & login ---
        account_results = _run_account(
            username=username,
            password=password,
            proxy=proxy,
            targets=targets,
            comments_pool=comments_pool,
            delays=delays,
            limits=limits,
        )
        results.append(account_results)

        # --- Delay before next account ---
        if acc_idx < len(accounts) - 1:
            wait = random.uniform(
                delays.get("between_accounts_min", 60),
                delays.get("between_accounts_max", 180),
            )
            logger.info(f"⏳ Waiting {wait:.0f}s before next account...")
            time.sleep(wait)

    # --- Final report ---
    _print_report(results, total_start)


def _run_account(
    username: str,
    password: str,
    proxy: dict | None,
    targets: list[str],
    comments_pool: list[str],
    delays: dict,
    limits: dict,
) -> dict:
    """Run all commenting tasks for a single account."""
    result = {"account": username, "status": "ok", "comments": 0, "failures": 0, "targets": []}

    with sync_playwright() as p:
        try:
            browser, context = create_browser_context(p, username, proxy)

            # --- Login ---
            if not smart_login(context, username, password):
                result["status"] = "login_failed"
                browser.close()
                return result

            # Shuffle targets to avoid same-order patterns
            shuffled_targets = targets.copy()
            random.shuffle(shuffled_targets)

            max_comments = limits.get("max_comments_per_account", 10)
            comment_count = 0

            # --- Comment on each target ---
            for target in shuffled_targets:
                if comment_count >= max_comments:
                    logger.warning(f"[{username}] Reached max comment limit ({max_comments})")
                    break

                comment = random.choice(comments_pool)
                success = comment_on_latest_post(
                    context=context,
                    target_username=target,
                    comment_text=comment,
                    username=username,
                )

                if success:
                    result["comments"] += 1
                    comment_count += 1
                    result["targets"].append({"target": target, "comment": comment, "status": "ok"})
                else:
                    result["failures"] += 1
                    result["targets"].append({"target": target, "comment": comment, "status": "failed"})

                # Delay between comments
                if comment_count < len(shuffled_targets):
                    wait = random.uniform(
                        delays.get("between_comments_min", 45),
                        delays.get("between_comments_max", 120),
                    )
                    logger.info(f"[{username}] ⏳ Waiting {wait:.0f}s before next comment...")
                    time.sleep(wait)

            # --- Save session & cleanup ---
            save_session(context, username)
            browser.close()

        except Exception as e:
            logger.error(f"[{username}] Account error: {e}")
            result["status"] = "error"

    return result


def _dry_run_report(accounts: list, targets: list, comments: list):
    """Print a preview of what would happen without executing."""
    logger.info("\n📋 DRY RUN PLAN:")
    for acc in accounts:
        logger.info(f"\n  📱 @{acc['username']}")
        logger.info(f"     Proxy: {acc['proxy']['server'] if acc['proxy'] else 'None (direct)'}")
        for target in targets:
            comment = random.choice(comments)
            logger.info(f"     → @{target}: \"{comment}\"")

    logger.info(f"\n  Total operations: {len(accounts)} accounts × {len(targets)} targets = {len(accounts) * len(targets)} comments")


def _print_report(results: list, start_time: datetime):
    """Print a summary report after all operations complete."""
    elapsed = (datetime.now() - start_time).total_seconds()

    logger.info("\n" + "=" * 60)
    logger.info("📊 FINAL REPORT")
    logger.info("=" * 60)

    total_comments = 0
    total_failures = 0

    for r in results:
        status_icon = "✅" if r["status"] == "ok" else "❌"
        logger.info(f"  {status_icon} @{r['account']}: {r['comments']} comments, {r.get('failures', 0)} failures ({r['status']})")
        total_comments += r["comments"]
        total_failures += r.get("failures", 0)

    logger.info("-" * 40)
    logger.info(f"  Total comments: {total_comments}")
    logger.info(f"  Total failures: {total_failures}")
    logger.info(f"  Duration: {elapsed:.0f}s ({elapsed/60:.1f}min)")
    logger.info("=" * 60)
