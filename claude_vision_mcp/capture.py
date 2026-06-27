"""Screen and window capture logic for macOS."""

import subprocess
import tempfile
import os
import io
import logging
from PIL import Image as PILImage, ImageGrab
from typing import Tuple

from .windows import find_window_id, get_window_list_with_ids

logger = logging.getLogger("claude-vision-mcp.capture")


def _resize_image(img: PILImage.Image, max_size: int) -> PILImage.Image:
    """Resize image so largest dimension equals max_size, preserving aspect ratio."""
    if max(img.size) <= max_size:
        return img
    img_copy = img.copy()
    img_copy.thumbnail((max_size, max_size), PILImage.Resampling.LANCZOS)
    return img_copy


def _image_to_png_bytes(img: PILImage.Image) -> bytes:
    """Convert PIL Image to PNG bytes."""
    buf = io.BytesIO()
    img.save(buf, format='PNG', optimize=True)
    return buf.getvalue()


def capture_full_screen(display: int = 0, max_size: int = 800) -> bytes:
    """
    Capture the full screen.

    Uses PIL.ImageGrab for all displays (fast, no temp files).
    Uses screencapture -D for a specific display.

    Args:
        display: Display index (0 = all, 1 = main, 2 = secondary, etc.)
        max_size: Maximum dimension for the output image.

    Returns:
        PNG image bytes.
    """
    if display == 0:
        img = ImageGrab.grab()
    else:
        temp_path = os.path.join(tempfile.gettempdir(), f"vision_mcp_screen_{os.getpid()}.png")
        try:
            cmd = ['/usr/sbin/screencapture', f'-D{display}', '-x', temp_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                raise RuntimeError(f"screencapture failed: {result.stderr}")
            if not os.path.exists(temp_path):
                raise RuntimeError("screencapture did not create output file")
            img = PILImage.open(temp_path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    img = _resize_image(img, max_size)
    return _image_to_png_bytes(img)


def capture_window(window_title: str, max_size: int = 800) -> Tuple[bytes, str]:
    """
    Capture a specific window by title (fuzzy match).

    Uses Swift/CoreGraphics to find window ID, then screencapture -l.

    Args:
        window_title: Full or partial window title to match.
        max_size: Maximum dimension for the output image.

    Returns:
        Tuple of (PNG bytes, matched window description string).

    Raises:
        ValueError: If no matching window is found.
    """
    win = find_window_id(window_title)
    if not win:
        available = get_window_list_with_ids()
        window_list = "\n".join(
            f"  - {w.owner_name}: {w.window_title}" for w in available[:15]
        )
        raise ValueError(
            f"No window found matching '{window_title}'. "
            f"Available windows:\n{window_list}"
        )

    temp_path = os.path.join(tempfile.gettempdir(), f"vision_mcp_window_{os.getpid()}.png")
    try:
        cmd = ['/usr/sbin/screencapture', '-l', str(win.window_id), '-x', '-o', temp_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode != 0:
            raise RuntimeError(f"screencapture -l failed: {result.stderr}")
        if not os.path.exists(temp_path):
            raise RuntimeError("screencapture did not create output file")
        img = PILImage.open(temp_path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    img = _resize_image(img, max_size)
    matched_desc = f"{win.owner_name} - {win.window_title} (window ID: {win.window_id})"
    return _image_to_png_bytes(img), matched_desc


def capture_region(x: int, y: int, width: int, height: int, max_size: int = 800) -> bytes:
    """
    Capture a specific screen region.

    Args:
        x, y: Top-left corner coordinates.
        width, height: Region dimensions.
        max_size: Maximum dimension for the output image.

    Returns:
        PNG image bytes.
    """
    bbox = (x, y, x + width, y + height)
    img = ImageGrab.grab(bbox=bbox)
    img = _resize_image(img, max_size)
    return _image_to_png_bytes(img)
