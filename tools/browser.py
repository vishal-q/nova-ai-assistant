"""
NOVA Assistant — Module 6B: Browser Automation
================================================
Opens the default browser and performs web / YouTube searches.
Uses subprocess and webbrowser for reliable cross-platform support.
"""

from __future__ import annotations

import subprocess
import urllib.parse
import webbrowser
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# Search URL templates
_GOOGLE_URL = "https://www.google.com/search?q={}"
_YOUTUBE_URL = "https://www.youtube.com/results?search_query={}"
_DUCKDUCKGO_URL = "https://duckduckgo.com/?q={}"


class BrowserController:
    """
    Controls the default web browser.

    Usage
    -----
    browser = BrowserController()
    browser.open_browser()
    browser.search_web("best Python books")
    browser.search_youtube("Arijit Singh songs")
    """

    def open_browser(self, url: Optional[str] = None) -> str:
        """
        Open the default browser, optionally at a specific URL.

        Args:
            url: URL to open. Defaults to the browser's home page.

        Returns:
            Status message.
        """
        target = url or "https://www.google.com"
        logger.info("Opening browser at: %s", target)
        try:
            webbrowser.open(target)
            return "Opening the browser."
        except Exception as e:
            # Fallback: use Windows start command
            try:
                subprocess.Popen(
                    ["start", target],
                    shell=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return "Opening the browser."
            except Exception as e2:
                msg = f"Failed to open browser: {e2}"
                logger.error(msg)
                return msg

    def search_web(self, query: str, engine: str = "duckduckgo") -> str:
        """
        Perform a web search in the default browser.

        Args:
            query:  Search query string.
            engine: "google" | "duckduckgo" (default, privacy-focused)

        Returns:
            Status message.
        """
        if not query.strip():
            return "Please provide a search query."

        encoded = urllib.parse.quote_plus(query)

        if engine == "google":
            url = _GOOGLE_URL.format(encoded)
        else:
            url = _DUCKDUCKGO_URL.format(encoded)

        logger.info("Web search [%s]: '%s' → %s", engine, query, url)

        try:
            webbrowser.open(url)
            return f"Searching the web for: {query}"
        except Exception as e:
            logger.error("Browser open failed: %s", e)
            return f"Could not open browser for search: {e}"

    def search_youtube(self, query: str) -> str:
        """
        Search YouTube in the default browser.

        Args:
            query: YouTube search query.

        Returns:
            Status message.
        """
        if not query.strip():
            return "Please tell me what to search on YouTube."

        encoded = urllib.parse.quote_plus(query)
        url = _YOUTUBE_URL.format(encoded)

        logger.info("YouTube search: '%s' → %s", query, url)

        try:
            webbrowser.open(url)
            return f"Searching YouTube for: {query}"
        except Exception as e:
            logger.error("YouTube browser open failed: %s", e)
            return f"Could not open YouTube: {e}"

    def open_url(self, url: str) -> str:
        """
        Navigate directly to a specific URL.

        Args:
            url: Full URL including http/https scheme.

        Returns:
            Status message.
        """
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        logger.info("Opening URL: %s", url)
        try:
            webbrowser.open(url)
            return f"Opening {url}"
        except Exception as e:
            logger.error("Failed to open URL %s: %s", url, e)
            return f"Could not open that URL: {e}"
