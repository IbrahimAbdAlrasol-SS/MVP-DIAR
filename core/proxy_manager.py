"""
Proxy Manager - Validates and manages proxy connections.

Each Instagram account should ideally have its own residential proxy.
Using the same IP for multiple accounts is the fastest way to get flagged.
"""

import requests
from loguru import logger


def validate_proxy(proxy: dict | None, timeout: int = 10) -> bool:
    """
    Test if a proxy is working by making a request to a public IP check service.

    Args:
        proxy: Playwright-format proxy dict with 'server' key.
        timeout: Connection timeout in seconds.

    Returns:
        True if proxy is functional, False otherwise.
    """
    if proxy is None:
        logger.info("No proxy configured - using direct connection.")
        return True

    server = proxy["server"]
    proxies = {}

    if server.startswith("socks5://"):
        proxies = {"http": server, "https": server}
    else:
        proxies = {"http": server, "https": server}

    # Add auth if present
    if "username" in proxy and "password" in proxy:
        scheme, host = server.split("://", 1)
        auth_server = f"{scheme}://{proxy['username']}:{proxy['password']}@{host}"
        proxies = {"http": auth_server, "https": auth_server}

    try:
        resp = requests.get(
            "https://httpbin.org/ip",
            proxies=proxies,
            timeout=timeout,
        )
        ip = resp.json().get("origin", "unknown")
        logger.success(f"Proxy OK - External IP: {ip}")
        return True
    except requests.RequestException as e:
        logger.error(f"Proxy FAILED ({server}): {e}")
        return False


def get_current_ip(proxy: dict | None = None, timeout: int = 10) -> str:
    """Get the current external IP (with or without proxy)."""
    try:
        proxies = None
        if proxy:
            server = proxy["server"]
            proxies = {"http": server, "https": server}

        resp = requests.get("https://httpbin.org/ip", proxies=proxies, timeout=timeout)
        return resp.json().get("origin", "unknown")
    except Exception:
        return "unknown"
