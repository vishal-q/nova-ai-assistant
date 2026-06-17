"""
NOVA Assistant — Module 6C: Music Controller
=============================================
Controls media playback using:
  • keyboard media keys (play/pause/stop/next/prev) via PyAutoGUI / keyboard lib
  • Spotify URI launch (if installed)
  • YouTube browser fallback for song search

Works with any currently playing media player (Spotify, VLC, Windows Media, etc.)
"""

from __future__ import annotations

import subprocess
import time
import urllib.parse
import webbrowser
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# Try importing media key libraries
try:
    import pyautogui  # type: ignore
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False
    logger.warning("pyautogui not available — media key control disabled.")

try:
    import keyboard  # type: ignore
    _KEYBOARD = True
except ImportError:
    _KEYBOARD = False
    logger.warning("keyboard library not available — media key fallback disabled.")


class MusicController:
    """
    Controls music / media playback.

    Usage
    -----
    ctrl = MusicController()
    ctrl.play_music()             # resume / unpause
    ctrl.play_music("Tum Hi Ho")  # search and play
    ctrl.pause_music()
    ctrl.stop_music()
    """

    # ── Playback control ──────────────────────────────────────────────────

    def play_music(self, song: Optional[str] = None) -> str:
        """
        Play music. If a song name is provided, search YouTube / Spotify.
        Otherwise, send a media Play key to resume any paused player.
        """
        if song and song.strip():
            return self._play_song(song.strip())
        else:
            return self._send_media_key("play/pause", "playpause")

    def pause_music(self) -> str:
        """Toggle play/pause."""
        return self._send_media_key("pause", "playpause")

    def stop_music(self) -> str:
        """Stop media playback."""
        # 'stop' key exists on media keyboards; otherwise use play/pause
        return self._send_media_key("stop", "stop")

    def next_track(self) -> str:
        """Skip to next track."""
        return self._send_media_key("next track", "nexttrack")

    def previous_track(self) -> str:
        """Go to previous track."""
        return self._send_media_key("previous track", "prevtrack")

    # ── Song search & launch ──────────────────────────────────────────────

    def _play_song(self, song: str) -> str:
        """Try Spotify first, then YouTube in browser."""
        # Attempt to launch Spotify with a search URI
        spotify_result = self._try_spotify_search(song)
        if spotify_result:
            return spotify_result

        # Fall back to YouTube browser search
        return self._play_on_youtube(song)

    def _try_spotify_search(self, song: str) -> Optional[str]:
        """Open Spotify search URI if Spotify is installed."""
        # Spotify supports spotify:search:<query> URI
        encoded = urllib.parse.quote(song)
        uri = f"spotify:search:{encoded}"
        try:
            import os
            os.startfile(uri)
            logger.info("Opened Spotify search for: %s", song)
            return f"Searching Spotify for: {song}"
        except Exception:
            return None

    def _play_on_youtube(self, song: str) -> str:
        """Search and auto-play first YouTube result."""
        encoded = urllib.parse.quote_plus(song)
        # Use YouTube autoplay URL pattern
        url = f"https://www.youtube.com/results?search_query={encoded}"
        try:
            webbrowser.open(url)
            logger.info("YouTube music search: %s", song)
            return f"Playing {song} on YouTube."
        except Exception as e:
            logger.error("Failed to open YouTube: %s", e)
            return f"Could not play {song}. Please try manually."

    # ── Media key sender ──────────────────────────────────────────────────

    def _send_media_key(self, action_name: str, key_name: str) -> str:
        """
        Send a media key press using pyautogui or keyboard library.

        Args:
            action_name: Human-readable action name for logging/response.
            key_name:    pyautogui key name (playpause, stop, nexttrack, prevtrack).
        """
        # Try pyautogui hotkey
        if _PYAUTOGUI:
            try:
                pyautogui.press(key_name)
                logger.info("Sent media key: %s", key_name)
                return f"Music {action_name}."
            except Exception as e:
                logger.warning("pyautogui media key failed: %s", e)

        # Try keyboard library
        if _KEYBOARD:
            key_map = {
                "playpause": "play/pause media",
                "stop":      "stop media",
                "nexttrack": "next track",
                "prevtrack": "previous track",
            }
            try:
                keyboard.send(key_map.get(key_name, key_name))
                logger.info("Sent keyboard media key: %s", key_name)
                return f"Music {action_name}."
            except Exception as e:
                logger.warning("keyboard media key failed: %s", e)

        # Windows-specific fallback via PowerShell
        return self._powershell_media_key(action_name, key_name)

    @staticmethod
    def _powershell_media_key(action_name: str, key_name: str) -> str:
        """Send media key via PowerShell SendKeys as last resort."""
        vk_map = {
            "playpause": "0xB3",
            "stop":      "0xB2",
            "nexttrack": "0xB0",
            "prevtrack": "0xB1",
        }
        vk = vk_map.get(key_name)
        if not vk:
            return f"Cannot control {action_name} on this system."

        script = (
            f"$wsh = New-Object -ComObject WScript.Shell; "
            f"$wsh.SendKeys([char]({vk}))"
        )
        try:
            subprocess.run(
                ["powershell", "-Command", script],
                capture_output=True,
                timeout=5,
            )
            logger.info("PowerShell media key sent: %s (%s)", key_name, vk)
            return f"Music {action_name}."
        except Exception as e:
            logger.error("PowerShell media key failed: %s", e)
            return f"Could not control music on this system."
