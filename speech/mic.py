"""
NOVA Assistant — Module 2A: Microphone Input Manager
=====================================================
Manages the PyAudio microphone stream and provides
raw PCM audio data to other components.
"""

from __future__ import annotations

from typing import Optional

import pyaudio

from config.settings import CHANNELS, CHUNK_SIZE, SAMPLE_RATE
from utils.logger import get_logger

logger = get_logger(__name__)


class MicrophoneStream:
    """
    Context-manager-friendly microphone stream wrapper.

    Usage
    -----
    with MicrophoneStream() as mic:
        while not done:
            chunk = mic.read_chunk()
            process(chunk)
    """

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        channels: int = CHANNELS,
        chunk_size: int = CHUNK_SIZE,
        device_index: Optional[int] = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.device_index = device_index

        self._pa: Optional[pyaudio.PyAudio] = None
        self._stream = None
        self._open = False

    # ── Context manager ───────────────────────────────────────────────────

    def __enter__(self) -> "MicrophoneStream":
        self.open()
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ── Public API ────────────────────────────────────────────────────────

    def open(self) -> None:
        """Open the microphone stream."""
        if self._open:
            return

        self._pa = pyaudio.PyAudio()

        try:
            self._stream = self._pa.open(
                rate=self.sample_rate,
                channels=self.channels,
                format=pyaudio.paInt16,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=self.chunk_size,
            )
            self._open = True
            logger.debug(
                "Microphone stream opened (rate=%d, channels=%d, chunk=%d)",
                self.sample_rate,
                self.channels,
                self.chunk_size,
            )
        except OSError as e:
            self._pa.terminate()
            self._pa = None
            raise RuntimeError(f"Could not open microphone: {e}") from e

    def close(self) -> None:
        """Close the microphone stream and release resources."""
        if not self._open:
            return

        try:
            if self._stream:
                self._stream.stop_stream()
                self._stream.close()
                self._stream = None
        except Exception as e:
            logger.warning("Error closing stream: %s", e)

        try:
            if self._pa:
                self._pa.terminate()
                self._pa = None
        except Exception as e:
            logger.warning("Error terminating PyAudio: %s", e)

        self._open = False
        logger.debug("Microphone stream closed.")

    def read_chunk(self) -> bytes:
        """
        Read one chunk of audio data from the microphone.

        Returns:
            Raw PCM bytes (int16, mono, 16 kHz by default)
        """
        if not self._open or self._stream is None:
            raise RuntimeError("Microphone stream is not open.")

        return self._stream.read(self.chunk_size, exception_on_overflow=False)

    @property
    def is_open(self) -> bool:
        return self._open

    # ── Static utilities ──────────────────────────────────────────────────

    @staticmethod
    def list_input_devices() -> list[dict]:
        """List all available audio input devices."""
        pa = pyaudio.PyAudio()
        devices = []
        try:
            for i in range(pa.get_device_count()):
                info = pa.get_device_info_by_index(i)
                if info.get("maxInputChannels", 0) > 0:
                    devices.append(
                        {
                            "index": i,
                            "name": info["name"],
                            "sample_rate": int(info["defaultSampleRate"]),
                            "channels": info["maxInputChannels"],
                        }
                    )
        finally:
            pa.terminate()
        return devices
