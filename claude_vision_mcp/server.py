"""Claude Vision MCP Server - Screen capture tools for Claude Code."""

from mcp.server.fastmcp import FastMCP, Context, Image
import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any

from .capture import capture_full_screen, capture_window, capture_region
from .windows import list_windows_applescript
from .browser import capture_webpage, cleanup_browser
from .compare import compare_images

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("claude-vision-mcp")


@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[Dict[str, Any]]:
    """Manage server startup and shutdown."""
    logger.info("Claude Vision MCP server starting up")

    try:
        from PIL import ImageGrab
        test_img = ImageGrab.grab()
        logger.info(f"Screen capture available: {test_img.size}")
    except Exception as e:
        logger.warning(
            f"Screen capture may not be available: {e}. "
            "Ensure Screen Recording permission is granted in "
            "System Settings > Privacy & Security > Screen Recording."
        )

    yield {}

    cleanup_browser()
    logger.info("Claude Vision MCP server shut down")


mcp = FastMCP("ClaudeVisionMCP", lifespan=server_lifespan)


@mcp.tool()
def capture_screen(ctx: Context, display: int = 0, max_size: int = 800) -> Image:
    """
    Capture a screenshot of the full screen or a specific display.

    Parameters:
    - display: Display number (0 = all displays combined, 1 = main, 2 = secondary). Default 0.
    - max_size: Maximum pixel dimension for the largest side. Default 800.
                Smaller = faster + fewer tokens. Use 400 for quick checks, 1200 for detail.

    Returns the screenshot as an Image.
    Requires Screen Recording permission in macOS System Settings.
    """
    try:
        image_bytes = capture_full_screen(display=display, max_size=max_size)
        logger.info(f"Screen captured (display={display}, max_size={max_size}, bytes={len(image_bytes)})")
        return Image(data=image_bytes, format="png")
    except Exception as e:
        logger.error(f"Screen capture failed: {e}")
        raise Exception(
            f"Screen capture failed: {e}. "
            "Make sure Screen Recording permission is enabled in "
            "System Settings > Privacy & Security > Screen Recording "
            "for your terminal application."
        )


@mcp.tool()
def capture_window_tool(ctx: Context, window_title: str, max_size: int = 800) -> Image:
    """
    Capture a screenshot of a specific window by its title.

    Searches for a window whose title contains the given text (case-insensitive).
    Also matches against application name. Use list_windows() first to see available windows.

    Parameters:
    - window_title: Full or partial window title to match (e.g., "Firefox", "Terminal", "Blender").
                    Also matches application names.
    - max_size: Maximum pixel dimension for the largest side. Default 800.

    Returns the screenshot as an Image.
    If no match is found, returns an error listing available windows.
    """
    try:
        image_bytes, matched_desc = capture_window(
            window_title=window_title, max_size=max_size
        )
        logger.info(f"Window captured: {matched_desc} (bytes={len(image_bytes)})")
        return Image(data=image_bytes, format="png")
    except ValueError as e:
        raise Exception(str(e))
    except Exception as e:
        logger.error(f"Window capture failed: {e}")
        raise Exception(f"Window capture failed: {e}")


@mcp.tool()
def capture_screen_region(
    ctx: Context,
    x: int,
    y: int,
    width: int,
    height: int,
    max_size: int = 800
) -> Image:
    """
    Capture a specific rectangular region of the screen.

    Parameters:
    - x: Left edge coordinate in pixels (0 = left edge of screen).
    - y: Top edge coordinate in pixels (0 = top edge of screen).
    - width: Width of the region in pixels.
    - height: Height of the region in pixels.
    - max_size: Maximum pixel dimension for the output. Default 800.

    Use capture_screen first to see the full screen and identify coordinates.
    Returns the captured region as an Image.
    """
    try:
        image_bytes = capture_region(x=x, y=y, width=width, height=height, max_size=max_size)
        logger.info(f"Region captured: ({x},{y}) {width}x{height} (bytes={len(image_bytes)})")
        return Image(data=image_bytes, format="png")
    except Exception as e:
        logger.error(f"Region capture failed: {e}")
        raise Exception(f"Region capture failed: {e}")


@mcp.tool()
def capture_webpage_tool(
    ctx: Context,
    url: str,
    viewport_width: int = 1280,
    viewport_height: int = 720,
    max_size: int = 800,
    full_page: bool = False,
    wait_for_selector: str = ""
) -> Image:
    """
    Capture a screenshot of a web page using a headless browser.

    Useful for capturing local dev servers (localhost), web apps, or any URL.
    The browser launches on first use and stays running for subsequent captures.

    Parameters:
    - url: The URL to capture (e.g., "http://localhost:3000", "https://example.com").
    - viewport_width: Browser viewport width in pixels. Default 1280.
    - viewport_height: Browser viewport height in pixels. Default 720.
    - max_size: Maximum pixel dimension for the output. Default 800.
    - full_page: If true, capture the entire scrollable page. Default false.
    - wait_for_selector: Optional CSS selector to wait for before capturing
                         (e.g., "#main-content", ".loaded"). Leave empty to skip.

    Returns the web page screenshot as an Image.
    """
    try:
        wait_for = wait_for_selector if wait_for_selector else None
        image_bytes = capture_webpage(
            url=url,
            viewport_width=viewport_width,
            viewport_height=viewport_height,
            max_size=max_size,
            wait_for=wait_for,
            full_page=full_page
        )
        logger.info(f"Webpage captured: {url} (bytes={len(image_bytes)})")
        return Image(data=image_bytes, format="png")
    except Exception as e:
        logger.error(f"Webpage capture failed: {e}")
        raise Exception(f"Webpage capture failed: {e}")


@mcp.tool()
def compare_screenshots(
    ctx: Context,
    image_path_1: str,
    image_path_2: str,
    max_size: int = 800
) -> str:
    """
    Compare two screenshots and describe visual differences.

    Analyzes pixel differences between two images and reports
    the percentage of changed pixels and the region of change.

    Useful for:
    - Verifying UI changes after code edits
    - Checking before/after visual regression
    - Confirming rendering output differences

    Parameters:
    - image_path_1: Absolute path to the first (baseline) image.
    - image_path_2: Absolute path to the second (comparison) image.
    - max_size: Maximum pixel dimension for analysis. Default 800.

    Returns a text description of the differences found.
    """
    try:
        if not os.path.exists(image_path_1):
            raise FileNotFoundError(f"Image not found: {image_path_1}")
        if not os.path.exists(image_path_2):
            raise FileNotFoundError(f"Image not found: {image_path_2}")

        _, description = compare_images(image_path_1, image_path_2, max_size=max_size)
        logger.info(f"Screenshots compared: {image_path_1} vs {image_path_2}")
        return description
    except Exception as e:
        logger.error(f"Screenshot comparison failed: {e}")
        raise Exception(f"Screenshot comparison failed: {e}")


@mcp.tool()
def list_windows(ctx: Context) -> str:
    """
    List all open windows with their application names and titles.

    Use this to find the correct window title before calling capture_window_tool.
    Returns a formatted list showing 'Application | Window Title' for each open window.

    No parameters required.
    """
    try:
        window_list = list_windows_applescript()
        if not window_list:
            return "No visible windows found."
        count = len(window_list.strip().split('\n'))
        return f"Open windows ({count}):\n{window_list}"
    except Exception as e:
        logger.error(f"Window listing failed: {e}")
        raise Exception(f"Window listing failed: {e}")


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
