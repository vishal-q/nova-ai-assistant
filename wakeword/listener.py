"""
NOVA Assistant — Module 1B: Wake Word Listener Coordinator
===========================================================
High-level coordinator that bridges the WakeWordDetector with
the rest of the NOVA pipeline.

Responsibilities:
- Start / stop the WakeWordDetector
- Expose a blocking `wait_for_wake()` method for synchronous pipelines
- Expose an event-driven callback interface for async pipelines
"""

from __future__ import annotations

import threading
from typing import Callable, Optional

from utils.logger import get_logger
from wakeword.detector import WakeWordDetector

logger = get_logger(__name__)


class WakeWordListener:
    """
    High-level listener that wraps WakeWordDetector and provides
    both blocking and callback-based wake detection interfaces.

    Example – blocking mode
    -----------------------
    listener = WakeWordListener()
    listener.start()
    while True:
        listener.wait_for_wake()          # blocks until wake word heard
        print("Wake word detected!")
        # ... process command ...

    Example – callback mode
    -----------------------
    def handle_wake():
        print("Wake word heard, starting command …")

    listener = WakeWordListener(on_wake=handle_wake)
    listener.start()
    """

    def __init__(self, on_wake: Optional[Callable[[], None]] = None) -> None:
        self._external_callback = on_wake
        self._wake_event = threading.Event()
        self._detector = WakeWordDetector(on_wake=self._internal_wake_handler)
        self._running = False

    # ── Public API ────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start the background wake word detection thread."""
        if self._running:
            logger.warning("WakeWordListener already running.")
            return
        self._running = True
        self._detector.start()
        logger.info("WakeWordListener started.")

    def stop(self) -> None:
        """Stop the background detection thread gracefully."""
        self._running = False
        self._detector.stop()
        # Unblock any waiting threads
        self._wake_event.set()
        logger.info("WakeWordListener stopped.")

    def wait_for_wake(self, timeout: Optional[float] = None) -> bool:
        """
        Block the calling thread until the wake word is detected.

        Args:
            timeout: Maximum seconds to wait; None = wait forever.

        Returns:
            True if wake word detected, False if timed out.
        """
        self._wake_event.clear()
        detected = self._wake_event.wait(timeout=timeout)
        if detected:
            logger.info("wait_for_wake() returned: wake word detected.")
        else:
            logger.debug("wait_for_wake() timed out after %.1fs", timeout)
        return detected

    def pause(self) -> None:
        """Pause detection (delegates to underlying detector)."""
        self._detector.pause()

    def resume(self) -> None:
        """Resume detection (delegates to underlying detector)."""
        self._detector.resume()

    @property
    def is_running(self) -> bool:
        return self._running

    # ── Internal ──────────────────────────────────────────────────────────

    def _internal_wake_handler(self) -> None:
        """Called by WakeWordDetector when wake word is heard."""
        logger.info("🔔 Wake word event received.")
        self._wake_event.set()

        if self._external_callback:
            try:
                self._external_callback()
            except Exception as e:
                logger.error("Error in external wake callback: %s", e, exc_info=True)
