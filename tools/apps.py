"""
NOVA Assistant — Module 6A: Application Launcher & Closer
==========================================================
Opens and closes desktop applications using subprocess / os.startfile.
Supports Windows application paths defined in config/settings.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from config.settings import APP_PATHS
from utils.logger import get_logger

logger = get_logger(__name__)

# Additional alias map for fuzzy app name matching
_APP_ALIASES: dict[str, str] = {
    # browsers
    "browser":          "chrome",
    "internet":         "chrome",
    "google chrome":    "chrome",
    "mozilla":          "firefox",
    "mozilla firefox":  "firefox",
    # editors
    "vs code":          "vscode",
    "visual studio code": "vscode",
    "code":             "vscode",
    # office
    "microsoft word":   "word",
    "microsoft excel":  "excel",
    "microsoft powerpoint": "powerpoint",
    "ppt":              "powerpoint",
    # system
    "command prompt":   "cmd",
    "terminal":         "cmd",
    "task manager":     "taskmgr",
    "file explorer":    "explorer",
    "files":            "explorer",
}


class AppController:
    """
    Launches and closes desktop applications.

    Usage
    -----
    ctrl = AppController()
    ctrl.open_app("chrome")
    ctrl.close_app("notepad")
    """

    def open_app(self, app_name: str) -> str:
        """
        Open an application by name.

        Args:
            app_name: Friendly name like "chrome", "spotify", "notepad".

        Returns:
            Human-readable status message.
        """
        resolved = self._resolve_app_name(app_name)
        if not resolved:
            msg = f"I don't know how to open '{app_name}'."
            logger.warning(msg)
            return msg

        canonical_name, app_path = resolved
        logger.info("Opening app: %s → %s", canonical_name, app_path)

        try:
            # Windows ms-settings: URI scheme
            if app_path.startswith("ms-"):
                os.startfile(app_path)
                return f"Opening {canonical_name}."

            # Executable or absolute path
            if os.path.isabs(app_path) or app_path.endswith(".exe"):
                if os.path.isabs(app_path) and not os.path.exists(app_path):
                    # Try launching by name only (might be in PATH)
                    return self._launch_by_name(canonical_name, app_path)
                subprocess.Popen(
                    [app_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return f"Opening {canonical_name}."

            # Simple command (e.g., notepad.exe, calc.exe)
            subprocess.Popen(
                app_path,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return f"Opening {canonical_name}."

        except FileNotFoundError:
            return self._launch_by_name(canonical_name, app_path)
        except Exception as e:
            msg = f"Failed to open {canonical_name}: {e}"
            logger.error(msg, exc_info=True)
            return msg

    def close_app(self, app_name: str) -> str:
        """
        Close / kill a running application by name.

        Args:
            app_name: Friendly app name.

        Returns:
            Human-readable status message.
        """
        resolved = self._resolve_app_name(app_name)
        process_name = resolved[0] if resolved else app_name.lower()

        # Map friendly names to process executable names
        process_map: dict[str, str] = {
            "chrome":       "chrome.exe",
            "firefox":      "firefox.exe",
            "spotify":      "Spotify.exe",
            "notepad":      "notepad.exe",
            "calculator":   "Calculator.exe",
            "vscode":       "Code.exe",
            "vlc":          "vlc.exe",
            "word":         "WINWORD.EXE",
            "excel":        "EXCEL.EXE",
            "powerpoint":   "POWERPNT.EXE",
            "paint":        "mspaint.exe",
        }

        exe = process_map.get(process_name, f"{process_name}.exe")
        logger.info("Closing process: %s", exe)

        try:
            result = subprocess.run(
                ["taskkill", "/F", "/IM", exe],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                return f"Closed {process_name}."
            else:
                # Try case-insensitive search
                output = subprocess.run(
                    ["tasklist"], capture_output=True, text=True
                ).stdout.lower()
                if app_name.lower() in output:
                    subprocess.run(
                        ["taskkill", "/F", "/IM", exe.lower()],
                        capture_output=True,
                    )
                    return f"Closed {process_name}."
                return f"{process_name} doesn't appear to be running."
        except Exception as e:
            msg = f"Failed to close {process_name}: {e}"
            logger.error(msg, exc_info=True)
            return msg

    # ── Helpers ───────────────────────────────────────────────────────────

    def _resolve_app_name(self, name: str) -> Optional[tuple[str, str]]:
        """
        Resolve a user-facing app name to (canonical_name, path).
        Returns None if not found.
        """
        name_lower = name.lower().strip()

        # Direct match
        if name_lower in APP_PATHS:
            return (name_lower, APP_PATHS[name_lower])

        # Alias match
        if name_lower in _APP_ALIASES:
            canonical = _APP_ALIASES[name_lower]
            if canonical in APP_PATHS:
                return (canonical, APP_PATHS[canonical])

        # Partial match against known app keys
        for key in APP_PATHS:
            if key in name_lower or name_lower in key:
                return (key, APP_PATHS[key])

        return None

    @staticmethod
    def _launch_by_name(app_name: str, original_path: str) -> str:
        """Last-resort attempt: use Windows 'start' command or 'where'."""
        try:
            subprocess.Popen(
                f'start "" "{original_path}"',
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return f"Opening {app_name}."
        except Exception as e:
            return (
                f"Could not open {app_name}. "
                f"Make sure it is installed. Error: {e}"
            )
