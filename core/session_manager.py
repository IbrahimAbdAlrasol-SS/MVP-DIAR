"""
Session Manager - Handles persistent browser sessions and credential security.

Solves two problems:
1. Avoids repeated logins (which Instagram flags as suspicious)
2. Encrypts passwords at rest using Fernet symmetric encryption
"""

import json
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from loguru import logger


BASE_DIR = Path(__file__).resolve().parent.parent
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

load_dotenv(BASE_DIR / ".env")


def get_fernet() -> Fernet | None:
    """Get Fernet cipher from environment key. Returns None if not configured."""
    key = os.getenv("FERNET_KEY")
    if key:
        try:
            return Fernet(key.encode())
        except Exception:
            logger.warning("Invalid FERNET_KEY in .env - passwords will be used as plaintext.")
    return None


def decrypt_password(password: str) -> str:
    """
    Decrypt a password if Fernet is configured, otherwise return as-is.

    This allows gradual migration: users can start with plaintext passwords
    and switch to encrypted ones later by setting FERNET_KEY.
    """
    fernet = get_fernet()
    if fernet is None:
        return password

    try:
        return fernet.decrypt(password.encode()).decode()
    except InvalidToken:
        # Password is probably still plaintext
        return password


def encrypt_password(password: str) -> str:
    """Encrypt a password using Fernet. Requires FERNET_KEY in .env."""
    fernet = get_fernet()
    if fernet is None:
        logger.warning("FERNET_KEY not set - returning plaintext password.")
        return password
    return fernet.encrypt(password.encode()).decode()


def has_saved_session(username: str) -> bool:
    """Check if a saved session exists for this account."""
    session_file = SESSIONS_DIR / f"{username}_session.json"
    return session_file.exists()


def delete_session(username: str):
    """Delete a saved session (forces re-login on next run)."""
    session_file = SESSIONS_DIR / f"{username}_session.json"
    if session_file.exists():
        session_file.unlink()
        logger.info(f"[{username}] Session deleted.")


def load_accounts() -> list[dict]:
    """
    Load accounts from config/accounts.json.

    Returns list of account dicts with decrypted passwords.
    Only returns accounts where enabled=True.
    """
    accounts_path = BASE_DIR / "config" / "accounts.json"
    with open(accounts_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    accounts = []
    for acc in data.get("accounts", []):
        if not acc.get("enabled", True):
            logger.info(f"[{acc['username']}] Skipped (disabled).")
            continue

        accounts.append({
            "username": acc["username"],
            "password": decrypt_password(acc["password"]),
            "proxy": _parse_proxy(acc.get("proxy")),
        })

    logger.info(f"Loaded {len(accounts)} enabled account(s).")
    return accounts


def _parse_proxy(proxy_str: str | None) -> dict | None:
    """
    Parse proxy string into Playwright proxy dict.

    Supports formats:
    - "http://ip:port"
    - "http://user:pass@ip:port"
    - "socks5://user:pass@ip:port"
    """
    if not proxy_str:
        return None

    proxy = {"server": proxy_str}

    # Extract credentials if present (user:pass@host format)
    if "@" in proxy_str:
        scheme_and_creds, host_part = proxy_str.rsplit("@", 1)
        scheme = scheme_and_creds.split("://")[0]
        creds = scheme_and_creds.split("://")[1]

        if ":" in creds:
            username, password = creds.split(":", 1)
            proxy["username"] = username
            proxy["password"] = password

        proxy["server"] = f"{scheme}://{host_part}"

    return proxy
