"""
NOVA Assistant — Module 2B: Voice Command Recorder
====================================================
Records a single voice command after the wake word fires.
Automatically stops when the user falls silent.
Saves audio to a temporary WAV file for the STT engine.
"""

from __future__ import annotations

import array
import math
import wave
from pathlib import Path
from typing import Optional

import numpy as np

from config.settings import (
    CHANNELS,
    CHUNK_SIZE,
    MAX_RECORD_SECONDS,
    SAMPLE_RATE,
    SILENCE_DURATION,
    SILENCE_THRESHOLD,
    TEMP_AUDIO_FILE,
)
from speech.mic import MicrophoneStream
from utils.logger import get_logger

logger = get_logger(__name__)

# Width in bytes for int16 PCM
SAMPLE_WIDTH = 2


class VoiceRecorder:
    """
    Records a single user command from the microphone.

    The recorder:
    1. Waits for the user to start speaking (above SILENCE_THRESHOLD)
    2. Records until silence is detected for SILENCE_DURATION seconds
    3. Saves the result as a 16-bit mono PCM WAV file

    Usage
    -----
    recorder = VoiceRecorder()
    path = recorder.record()    # blocks until recording done
    # path is the WAV file location, or None if nothing was captured
    """

    def __init__(
        self,
        output_path: str = TEMP_AUDIO_FILE,
        sample_rate: int = SAMPLE_RATE,
        silence_threshold: int = SILENCE_THRESHOLD,
        silence_duration: float = SILENCE_DURATION,
        max_seconds: float = MAX_RECORD_SECONDS,
    ) -> None:
        self.output_path = output_path
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_seconds = max_seconds
        self._chunks_per_second = sample_rate / CHUNK_SIZE

    def record(self) -> Optional[str]:
        """
        Record one voice command and save to WAV.

        Returns:
            Path to the saved WAV file, or None if recording failed / was silent.
        """
        logger.info("🎤 Listening for command …")
        frames: list[bytes] = []

        # Counters
        silence_chunks = 0
        speech_detected = False
        total_chunks = 0

        max_chunks = int(self.max_seconds * self._chunks_per_second)
        silence_chunks_threshold = int(self.silence_duration * self._chunks_per_second)
        # Require at least 0.3 s of speech before we start watching for silence
        min_speech_chunks = int(0.3 * self._chunks_per_second)

        try:
            with MicrophoneStream(sample_rate=self.sample_rate) as mic:
                while total_chunks < max_chunks:
                    chunk = mic.read_chunk()
                    frames.append(chunk)
                    total_chunks += 1

                    rms = self._compute_rms(chunk)

                    if rms > self.silence_threshold:
                        if not speech_detected:
                            logger.debug("Speech started (RMS=%.0f)", rms)
                            speech_detected = True
                        silence_chunks = 0
                    else:
                        if speech_detected and total_chunks > min_speech_chunks:
                            silence_chunks += 1
                            if silence_chunks >= silence_chunks_threshold:
                                logger.debug(
                                    "Silence detected for %.1fs — stopping recording.",
                                    self.silence_duration,
                                )
                                break

        except RuntimeError as e:
            logger.error("Microphone error during recording: %s", e)
            return None

        if not speech_detected:
            logger.info("No speech detected — discarding recording.")
            return None

        # Trim leading/trailing silence frames
        frames = self._trim_silence(frames)

        if not frames:
            logger.info("Recording trimmed to empty — discarding.")
            return None

        return self._save_wav(frames)

    # ── Private helpers ───────────────────────────────────────────────────

    @staticmethod
    def _compute_rms(chunk: bytes) -> float:
        """Calculate root-mean-square energy of a PCM chunk."""
        if not chunk:
            return 0.0
        audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
        return float(np.sqrt(np.mean(audio ** 2))) if audio.size > 0 else 0.0

    def _trim_silence(self, frames: list[bytes]) -> list[bytes]:
        """Remove silent chunks from the beginning and end of the recording."""
        # Find first loud chunk
        start = 0
        for i, frame in enumerate(frames):
            if self._compute_rms(frame) > self.silence_threshold:
                start = max(0, i - 2)  # Keep 2 chunks of pre-roll
                break

        # Find last loud chunk
        end = len(frames)
        for i in range(len(frames) - 1, -1, -1):
            if self._compute_rms(frames[i]) > self.silence_threshold:
                end = min(len(frames), i + 5)  # Keep 5 chunks of post-roll
                break

        return frames[start:end]

    def _save_wav(self, frames: list[bytes]) -> Optional[str]:
        """Write PCM frames to a WAV file."""
        Path(self.output_path).parent.mkdir(parents=True, exist_ok=True)

        try:
            with wave.open(self.output_path, "wb") as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(SAMPLE_WIDTH)
                wf.setframerate(self.sample_rate)
                wf.writeframes(b"".join(frames))

            duration = len(frames) * CHUNK_SIZE / self.sample_rate
            logger.info(
                "Recording saved: %s (%.1fs)", self.output_path, duration
            )
            return self.output_path

        except Exception as e:
            logger.error("Failed to save WAV file: %s", e, exc_info=True)
            return None
