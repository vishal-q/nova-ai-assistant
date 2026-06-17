"""
NOVA Assistant — Module 9: Text-to-Speech (TTS) Speaker
=========================================================
Converts text responses into natural spoken audio and plays them back.

Engine priority (best-first):
  1. Piper TTS           — fast, local, natural voices (recommended)
  2. Coqui TTS (TTS)     — higher quality, heavier
  3. pyttsx3             — Windows SAPI offline fallback (always available)
  4. gTTS                — online fallback (requires internet)

All engines work offline except gTTS.
"""

from __future__ import annotations

import os
import queue
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from config.settings import (
    ASSISTANT_NAME,
    PIPER_EXECUTABLE,
    PIPER_MODEL,
    PIPER_MODELS_DIR,
    TTS_ENGINE,
    TTS_OUTPUT_FILE,
    TTS_SPEED,
)
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Engine availability flags ─────────────────────────────────────────────
try:
    import pyttsx3  # type: ignore
    _PYTTSX3_AVAILABLE = True
    logger.info("pyttsx3 available (Windows SAPI offline TTS).")
except ImportError:
    _PYTTSX3_AVAILABLE = False

try:
    from TTS.api import TTS as CoquiTTS  # type: ignore
    _COQUI_AVAILABLE = True
    logger.info("Coqui TTS available.")
except ImportError:
    _COQUI_AVAILABLE = False

try:
    import pygame  # type: ignore
    _PYGAME_AVAILABLE = True
except ImportError:
    _PYGAME_AVAILABLE = False

try:
    import soundfile as sf  # type: ignore
    import sounddevice as sd  # type: ignore
    _SOUNDDEVICE_AVAILABLE = True
except ImportError:
    _SOUNDDEVICE_AVAILABLE = False


class TTSSpeaker:
    """
    Unified text-to-speech speaker for NOVA.

    Usage
    -----
    speaker = TTSSpeaker()
    speaker.speak("Hello! I am Nova, your personal assistant.")
    speaker.speak_async("Processing your request.")
    """

    def __init__(self, engine: str = TTS_ENGINE) -> None:
        self.engine = engine
        self._speech_queue: queue.Queue[Optional[str]] = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._pyttsx3_engine = None
        self._coqui_model = None
        self._speaking = False

        self._initialize_engine()
        self._start_worker()

    # ── Initialization ────────────────────────────────────────────────────

    def _initialize_engine(self) -> None:
        """Initialize the best available TTS engine."""

        if self.engine == "piper":
            if self._check_piper_available():
                logger.info("Piper TTS selected.")
                return
            logger.warning("Piper TTS not found — trying next engine.")

        if self.engine in ("piper", "coqui"):
            if _COQUI_AVAILABLE:
                try:
                    logger.info("Loading Coqui TTS model (this may take a moment)…")
                    self._coqui_model = CoquiTTS("tts_models/en/ljspeech/tacotron2-DDC")
                    self.engine = "coqui"
                    logger.info("Coqui TTS loaded.")
                    return
                except Exception as e:
                    logger.warning("Coqui TTS failed to load: %s", e)

        # Always-available fallback: pyttsx3
        if _PYTTSX3_AVAILABLE:
            try:
                self._pyttsx3_engine = pyttsx3.init()
                self._configure_pyttsx3()
                self.engine = "pyttsx3"
                logger.info("pyttsx3 TTS active (Windows SAPI).")
                return
            except Exception as e:
                logger.error("pyttsx3 init failed: %s", e)

        logger.warning(
            "⚠  No TTS engine available! Install pyttsx3: pip install pyttsx3"
        )
        self.engine = "none"

    def _configure_pyttsx3(self) -> None:
        """Configure pyttsx3 to use a female voice (Zira/Hazel on Windows)."""
        if not self._pyttsx3_engine:
            return
        try:
            voices = self._pyttsx3_engine.getProperty("voices")

            # Priority: Zira (US female) > Hazel (UK female) > any female
            female_priority = ["zira", "hazel", "susan", "helena"]
            selected = None

            for priority_name in female_priority:
                for voice in voices:
                    if priority_name in voice.name.lower():
                        selected = voice
                        break
                if selected:
                    break

            # Fallback: any voice with 'female' in name
            if not selected:
                for voice in voices:
                    if "female" in voice.name.lower() or "female" in voice.id.lower():
                        selected = voice
                        break

            if selected:
                self._pyttsx3_engine.setProperty("voice", selected.id)
                logger.info("TTS female voice selected: %s", selected.name)
            else:
                logger.warning("No female voice found — using system default.")

            # Speech rate & volume
            self._pyttsx3_engine.setProperty("rate", int(170 * TTS_SPEED))
            self._pyttsx3_engine.setProperty("volume", 0.95)
        except Exception as e:
            logger.warning("pyttsx3 configuration error: %s", e)

    # ── Public API ────────────────────────────────────────────────────────

    def speak(self, text: str) -> None:
        """
        Speak text synchronously (blocks until done).

        Args:
            text: Text to synthesize and play.
        """
        if not text or not text.strip():
            return

        text = self._clean_text(text)
        logger.info("Speaking: '%s'", text[:80])
        self._speak_now(text)

    def speak_async(self, text: str) -> None:
        """
        Queue text for asynchronous speech (non-blocking).

        Args:
            text: Text to synthesize and play.
        """
        if not text or not text.strip():
            return
        text = self._clean_text(text)
        self._speech_queue.put(text)

    def stop(self) -> None:
        """Stop current speech and clear queue."""
        # Clear queue
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
            except queue.Empty:
                break

        if self.engine == "pyttsx3" and self._pyttsx3_engine:
            try:
                self._pyttsx3_engine.stop()
            except Exception:
                pass

    def shutdown(self) -> None:
        """Gracefully stop the worker thread."""
        self._speech_queue.put(None)  # Poison pill
        if self._worker_thread:
            self._worker_thread.join(timeout=5)

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    # ── Engine dispatchers ────────────────────────────────────────────────

    def _speak_now(self, text: str) -> None:
        """Dispatch to the active engine."""
        self._speaking = True
        try:
            if self.engine == "piper":
                self._speak_piper(text)
            elif self.engine == "coqui":
                self._speak_coqui(text)
            elif self.engine == "pyttsx3":
                self._speak_pyttsx3(text)
            else:
                logger.warning("No TTS engine — cannot speak: '%s'", text)
                print(f"\n🔊 NOVA: {text}\n")
        except Exception as e:
            logger.error("TTS speak error: %s", e, exc_info=True)
            # Emergency fallback: print to console
            print(f"\n🔊 NOVA: {text}\n")
        finally:
            self._speaking = False

    # ── Piper TTS ──────────────────────────────────────────────────────────

    def _check_piper_available(self) -> bool:
        """Check if the piper binary is accessible."""
        try:
            result = subprocess.run(
                [PIPER_EXECUTABLE, "--version"],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def _speak_piper(self, text: str) -> None:
        """
        Synthesize with Piper TTS and play back.
        Piper reads text from stdin and writes WAV to a file.
        """
        model_path = Path(PIPER_MODELS_DIR) / f"{PIPER_MODEL}.onnx"
        config_path = Path(PIPER_MODELS_DIR) / f"{PIPER_MODEL}.onnx.json"

        if not model_path.exists():
            logger.warning(
                "Piper model not found: %s\n"
                "Download from https://github.com/rhasspy/piper/releases\n"
                "Falling back to pyttsx3.",
                model_path,
            )
            self.engine = "pyttsx3"
            if not self._pyttsx3_engine and _PYTTSX3_AVAILABLE:
                self._pyttsx3_engine = pyttsx3.init()
                self._configure_pyttsx3()
            self._speak_pyttsx3(text)
            return

        output_file = TTS_OUTPUT_FILE
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            PIPER_EXECUTABLE,
            "--model", str(model_path),
            "--config", str(config_path),
            "--output_file", output_file,
        ]

        try:
            result = subprocess.run(
                cmd,
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr.decode())

            self._play_audio_file(output_file)

        except Exception as e:
            logger.error("Piper TTS error: %s", e)
            # Fallback
            self.engine = "pyttsx3"
            if _PYTTSX3_AVAILABLE:
                if not self._pyttsx3_engine:
                    self._pyttsx3_engine = pyttsx3.init()
                    self._configure_pyttsx3()
                self._speak_pyttsx3(text)

    # ── Coqui TTS ────────────────────────────────────────────────────────

    def _speak_coqui(self, text: str) -> None:
        """Synthesize with Coqui TTS."""
        output_file = TTS_OUTPUT_FILE
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        try:
            self._coqui_model.tts_to_file(text=text, file_path=output_file)
            self._play_audio_file(output_file)
        except Exception as e:
            logger.error("Coqui TTS error: %s", e)
            self.engine = "pyttsx3"
            self._speak_pyttsx3(text)

    # ── pyttsx3 TTS ───────────────────────────────────────────────────────

    def _speak_pyttsx3(self, text: str) -> None:
        """Synthesize and play using Windows SAPI via pyttsx3."""
        if not self._pyttsx3_engine:
            logger.error("pyttsx3 engine not initialized.")
            print(f"\n🔊 NOVA: {text}\n")
            return
        try:
            self._pyttsx3_engine.say(text)
            self._pyttsx3_engine.runAndWait()
        except Exception as e:
            logger.error("pyttsx3 speak error: %s", e)
            print(f"\n🔊 NOVA: {text}\n")

    # ── Audio playback ────────────────────────────────────────────────────

    def _play_audio_file(self, filepath: str) -> None:
        """Play a WAV audio file using the best available method."""
        if not Path(filepath).exists():
            logger.error("Audio file not found: %s", filepath)
            return

        # Method 1: sounddevice + soundfile
        if _SOUNDDEVICE_AVAILABLE:
            try:
                data, samplerate = sf.read(filepath, dtype="float32")
                sd.play(data, samplerate)
                sd.wait()
                return
            except Exception as e:
                logger.warning("sounddevice playback failed: %s", e)

        # Method 2: pygame mixer
        if _PYGAME_AVAILABLE:
            try:
                pygame.mixer.init()
                pygame.mixer.music.load(filepath)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
                return
            except Exception as e:
                logger.warning("pygame playback failed: %s", e)

        # Method 3: Windows playsound via PowerShell
        try:
            script = (
                f"(New-Object Media.SoundPlayer '{filepath}').PlaySync();"
            )
            subprocess.run(
                ["powershell", "-Command", script],
                capture_output=True,
                timeout=30,
            )
            return
        except Exception as e:
            logger.error("PowerShell audio playback failed: %s", e)

        # Method 4: Windows built-in
        try:
            os.startfile(filepath)
            time.sleep(3)  # Rough wait; file is short
        except Exception as e:
            logger.error("os.startfile playback failed: %s", e)

    # ── Worker thread ─────────────────────────────────────────────────────

    def _start_worker(self) -> None:
        """Start the async speech worker thread."""
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            name="TTSWorker",
            daemon=True,
        )
        self._worker_thread.start()

    def _worker_loop(self) -> None:
        """Consume items from the speech queue."""
        while True:
            text = self._speech_queue.get()
            if text is None:  # Shutdown signal
                break
            try:
                self._speak_now(text)
            except Exception as e:
                logger.error("Worker TTS error: %s", e)
            finally:
                self._speech_queue.task_done()

    # ── Utility ───────────────────────────────────────────────────────────

    @staticmethod
    def _clean_text(text: str) -> str:
        """Remove markdown and special formatting not suitable for TTS."""
        import re
        # Remove markdown bold/italic
        text = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", text)
        # Remove markdown headers
        text = re.sub(r"^#+\s+", "", text, flags=re.MULTILINE)
        # Remove bullet points
        text = re.sub(r"^\s*[-•*]\s+", "", text, flags=re.MULTILINE)
        # Remove URLs
        text = re.sub(r"https?://\S+", "", text)
        # Collapse multiple spaces/newlines
        text = re.sub(r"\s+", " ", text)
        return text.strip()
