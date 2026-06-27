"""macOS window enumeration and ID resolution."""

import subprocess
import logging
from typing import List, Optional
from dataclasses import dataclass

logger = logging.getLogger("claude-vision-mcp.windows")


@dataclass
class WindowInfo:
    """Information about an open window."""
    window_id: int
    owner_name: str
    window_title: str


def list_windows_applescript() -> str:
    """
    List all visible windows using AppleScript.
    Returns formatted string of 'AppName | WindowTitle' lines.
    """
    script = '''
    tell application "System Events"
        set output to ""
        repeat with proc in (every process whose visible is true)
            set procName to name of proc
            try
                repeat with win in (every window of proc)
                    set winTitle to name of win
                    set output to output & procName & " | " & winTitle & linefeed
                end repeat
            end try
        end repeat
        return output
    end tell
    '''
    result = subprocess.run(
        ['osascript', '-e', script],
        capture_output=True, text=True, timeout=10
    )
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript error: {result.stderr}")
    return result.stdout.strip()


def get_window_list_with_ids() -> List[WindowInfo]:
    """
    Get window list with CGWindow IDs using Swift/CoreGraphics.
    These IDs are required for screencapture -l.
    """
    swift_code = (
        'import CoreGraphics; '
        'let wl = CGWindowListCopyWindowInfo('
        '[.optionOnScreenOnly, .excludeDesktopElements], '
        'kCGNullWindowID) as? [[String: Any]] ?? []; '
        'for w in wl { '
        'if let layer = w["kCGWindowLayer"] as? Int, layer == 0, '
        'let name = w["kCGWindowName"] as? String, name.count > 0, '
        'let owner = w["kCGWindowOwnerName"] as? String, '
        'let wid = w["kCGWindowNumber"] as? Int '
        '{ print("\\(wid)|\\(owner)|\\(name)") } }'
    )
    result = subprocess.run(
        ['/usr/bin/swift', '-e', swift_code],
        capture_output=True, text=True, timeout=10
    )
    if result.returncode != 0:
        raise RuntimeError(f"Swift CGWindowList error: {result.stderr[:300]}")

    windows = []
    for line in result.stdout.strip().split('\n'):
        if not line:
            continue
        parts = line.split('|', 2)
        if len(parts) == 3:
            windows.append(WindowInfo(
                window_id=int(parts[0]),
                owner_name=parts[1],
                window_title=parts[2]
            ))
    return windows


def find_window_id(title_query: str) -> Optional[WindowInfo]:
    """
    Find a window by title (case-insensitive substring match).
    Returns the first matching WindowInfo or None.
    """
    windows = get_window_list_with_ids()
    query_lower = title_query.lower()
    for win in windows:
        if query_lower in win.window_title.lower() or query_lower in win.owner_name.lower():
            return win
    return None
