"""
MVP DIAR - Instagram Automation System
=======================================

Entry point for the Instagram multi-account commenting bot.

Usage:
    python main.py              # Run the full orchestrator
    python main.py --dry-run    # Preview actions without executing
    python main.py --encrypt    # Encrypt a password for config

Architecture:
    main.py → orchestrator → [login + comment] per account
                                ↓
                          browser_factory (Playwright + stealth)
                          human_behavior (typing, clicking, scrolling)
                          session_manager (cookies, encryption)
                          proxy_manager (validation)
"""

import sys
from pathlib import Path
from loguru import logger

from tasks.orchestrator import run_orchestrator
from core.session_manager import encrypt_password


# --- Configure logging ---
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

# Remove default handler and add custom ones
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{message}</cyan>",
    level="INFO",
)
logger.add(
    LOG_DIR / "bot_{time:YYYY-MM-DD}.log",
    rotation="1 day",
    retention="7 days",
    level="DEBUG",
    encoding="utf-8",
)


def main():
    args = sys.argv[1:]

    # --- Encrypt mode ---
    if "--encrypt" in args:
        print("\n🔐 Password Encryption Tool")
        print("=" * 40)
        password = input("Enter password to encrypt: ")
        encrypted = encrypt_password(password)
        print(f"\nEncrypted: {encrypted}")
        print("\nPaste this into config/accounts.json as the password value.")
        return

    # --- Dry run mode ---
    dry_run = "--dry-run" in args

    # --- Run ---
    logger.info("=" * 60)
    logger.info("🤖 MVP DIAR - Instagram Automation System")
    logger.info("=" * 60)

    try:
        run_orchestrator(dry_run=dry_run)
    except KeyboardInterrupt:
        logger.warning("\n⏹️  Stopped by user (Ctrl+C)")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")


if __name__ == "__main__":
    main()
