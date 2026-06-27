"""Playwright-based web page screenshot capture."""

import io
import logging
from typing import Optional
from PIL import Image as PILImage

logger = logging.getLogger("claude-vision-mcp.browser")

_playwright = None
_browser = None


def _get_browser():
    """Lazy-initialize Playwright browser. Only starts when first needed."""
    global _playwright, _browser
    if _browser is not None:
        return _browser

    from playwright.sync_api import sync_playwright
    _playwright = sync_playwright().start()
    _browser = _playwright.chromium.launch(headless=True)
    logger.info("Playwright browser launched (headless Chromium)")
    return _browser


def cleanup_browser():
    """Clean up browser resources. Called on server shutdown."""
    global _playwright, _browser
    if _browser:
        try:
            _browser.close()
        except Exception:
            pass
        _browser = None
    if _playwright:
        try:
            _playwright.stop()
        except Exception:
            pass
        _playwright = None
    logger.info("Playwright browser cleaned up")


def capture_webpage(
    url: str,
    viewport_width: int = 1280,
    viewport_height: int = 720,
    max_size: int = 800,
    wait_for: Optional[str] = None,
    full_page: bool = False
) -> bytes:
    """
    Navigate to a URL and capture a screenshot.

    Args:
        url: The URL to navigate to.
        viewport_width: Browser viewport width.
        viewport_height: Browser viewport height.
        max_size: Maximum dimension for the output image.
        wait_for: Optional CSS selector to wait for before capture.
        full_page: If True, capture the full scrollable page.

    Returns:
        PNG image bytes.
    """
    browser = _get_browser()
    page = browser.new_page(viewport={"width": viewport_width, "height": viewport_height})

    try:
        page.goto(url, wait_until="networkidle", timeout=30000)

        if wait_for:
            page.wait_for_selector(wait_for, timeout=10000)

        screenshot_bytes = page.screenshot(full_page=full_page, type="png")

        img = PILImage.open(io.BytesIO(screenshot_bytes))
        if max(img.size) > max_size:
            img.thumbnail((max_size, max_size), PILImage.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format='PNG', optimize=True)
            return buf.getvalue()

        return screenshot_bytes
    finally:
        page.close()
