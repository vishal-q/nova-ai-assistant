"""
NOVA Assistant — Module 1A: Wake Word Detector
================================================
Always-on background listener that detects the "Hey Nova" wake word.

Primary engine : OpenWakeWord (openwakeword)
Fallback engine: Keyword matching on Vosk transcription
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable, Optional

import numpy as np
import pyaudio

from config.settings import (
    SAMPLE_RATE,
    WAKE_WORD,
    WAKE_WORD_THRESHOLD,
    WAKEWORD_CHUNK_SIZE,
)
from utils.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# OpenWakeWord availability flag
# ─────────────────────────────────────────────────────────────────────────────
try:
    from openwakeword.model import Model as OWWModel  # type: ignore

    _OWW_AVAILABLE = True
    logger.info("OpenWakeWord library loaded successfully.")
except ImportError:
    _OWW_AVAILABLE = False
    logger.warning(
        "OpenWakeWord not installed. Falling back to energy-based keyword detector. "
        "Install with: pip install openwakeword"
    )

# ─────────────────────────────────────────────────────────────────────────────
# Custom "Hey Nova" model availability
# ─────────────────────────────────────────────────────────────────────────────
import json
import os as _os
_CUSTOM_MODEL_PATH = "data/wakeword_samples/hey_nova_model.json"
_CUSTOM_MODEL_AVAILABLE = _os.path.exists(_CUSTOM_MODEL_PATH)
if _CUSTOM_MODEL_AVAILABLE:
    logger.info("✅ Custom 'Hey Nova' model found! Using it for wake word detection.")
else:
    logger.info("No custom 'Hey Nova' model — using hey_jarvis proxy."
                " Run: python wakeword/train_hey_nova.py to train your own.")


class WakeWordDetector:
    """
    Continuously monitors the microphone and fires a callback
    when the wake word 'Hey Nova' is detected.

    Usage
    -----
    detector = WakeWordDetector(on_wake=my_callback)
    detector.start()          # non-blocking background thread
    # ... application runs ...
    detector.stop()
    """

    def __init__(
        self,
        on_wake: Optional[Callable[[], None]] = None,
        threshold: float = WAKE_WORD_THRESHOLD,
    ) -> None:
        self.on_wake = on_wake or (lambda: None)
        self.threshold = threshold
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._audio_queue: queue.Queue[bytes] = queue.Queue()
        self._paused = False  # Paused while processing a command
        self._pa: Optional[pyaudio.PyAudio] = None
        self._stream = None
        self._oww_model: Optional[OWWModel] = None

    # ── Public API ────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start wake-word detection in a background daemon thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("WakeWordDetector is already running.")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="WakeWordDetector",
            daemon=True,
        )
        self._thread.start()

        # Also start keyboard Enter-key trigger thread for easy testing
        self._keyboard_thread = threading.Thread(
            target=self._keyboard_trigger_loop,
            name="KeyboardTrigger",
            daemon=True,
        )
        self._keyboard_thread.start()

        logger.info("Wake word detection started — listening for '%s'", WAKE_WORD)
        logger.info("💡 Tip: Press ENTER in this terminal to trigger NOVA manually.")

    def _keyboard_trigger_loop(self) -> None:
        """Allow pressing Enter in terminal as manual wake trigger."""
        import sys
        print("\n💡 Press ENTER anytime to activate NOVA manually.\n")
        while not self._stop_event.is_set():
            try:
                line = sys.stdin.readline()
                if line is not None and not self._paused:
                    logger.info("Manual Enter-key wake trigger!")
                    self._trigger_wake()
            except Exception:
                break

    def stop(self) -> None:
        """Signal the detector thread to stop and clean up."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        self._cleanup_audio()
        logger.info("Wake word detection stopped.")

    def pause(self) -> None:
        """Temporarily pause detection (e.g., while recording a command)."""
        self._paused = True

    def resume(self) -> None:
        """Resume detection after command processing is done."""
        self._paused = False
        logger.debug("Wake word detection resumed.")

    # ── Internal: audio loop ──────────────────────────────────────────────

    def _run_loop(self) -> None:
        """Main detection loop — runs inside the daemon thread."""
        self._pa = pyaudio.PyAudio()

        # Use custom Hey Nova model if available
        if _CUSTOM_MODEL_AVAILABLE:
            self._run_custom_hey_nova()
        elif _OWW_AVAILABLE:
            self._run_openwakeword()
        else:
            logger.info("Using fallback energy-threshold + Vosk keyword detector.")
            self._run_fallback()

    def _run_custom_hey_nova(self) -> None:
        """
        Detect 'Hey Nova' using the custom trained embedding model.
        Falls back to OpenWakeWord if something goes wrong.
        """
        import wave as _wave

        try:
            with open(_CUSTOM_MODEL_PATH) as f:
                model_cfg = json.load(f)

            mean_emb = np.array(model_cfg["mean_embedding"])
            threshold = float(model_cfg.get("threshold", 0.75))
            logger.info(
                "Custom 'Hey Nova' detector active (threshold=%.3f)", threshold
            )

            stream = self._pa.open(
                rate=SAMPLE_RATE, channels=1,
                format=pyaudio.paInt16, input=True,
                frames_per_buffer=WAKEWORD_CHUNK_SIZE,
            )

            buffer = []
            buffer_size = int(SAMPLE_RATE / WAKEWORD_CHUNK_SIZE * 1.5)

            while not self._stop_event.is_set():
                if self._paused:
                    time.sleep(0.05)
                    buffer = []
                    continue

                chunk = stream.read(WAKEWORD_CHUNK_SIZE, exception_on_overflow=False)
                buffer.append(chunk)

                if len(buffer) >= buffer_size:
                    # Save temp WAV and compute similarity
                    tmp = "data/audio/waketest_tmp.wav"
                    with _wave.open(tmp, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(SAMPLE_RATE)
                        wf.writeframes(b"".join(buffer))

                    emb = self._compute_embedding(tmp)
                    cos_sim = float(np.dot(emb, mean_emb) / (
                        np.linalg.norm(emb) * np.linalg.norm(mean_emb) + 1e-8
                    ))

                    if cos_sim >= threshold:
                        logger.info(
                            "🔔 'Hey Nova' detected! (similarity=%.3f)", cos_sim
                        )
                        self._trigger_wake()
                        time.sleep(1.0)
                        buffer = []
                    else:
                        buffer = buffer[buffer_size // 2:]

            stream.stop_stream()
            stream.close()

        except Exception as e:
            logger.error("Custom Hey Nova detector error: %s — falling back to OWW", e)
            if _OWW_AVAILABLE:
                self._run_openwakeword()
            else:
                self._run_fallback()

    @staticmethod
    def _compute_embedding(wav_path: str) -> np.ndarray:
        """Simple energy-based audio fingerprint."""
        try:
            import librosa  # type: ignore
            y, sr = librosa.load(wav_path, sr=SAMPLE_RATE, mono=True)
            mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
            return np.mean(mfcc, axis=1)
        except ImportError:
            import wave as _wave
            with _wave.open(wav_path, "rb") as wf:
                data = wf.readframes(wf.getnframes())
            audio = np.frombuffer(data, dtype=np.int16).astype(np.float32)
            chunk_size = max(1, len(audio) // 13)
            features = []
            for i in range(13):
                chunk = audio[i * chunk_size:(i + 1) * chunk_size]
                features.append(float(np.mean(np.abs(chunk))) if len(chunk) > 0 else 0.0)
            return np.array(features)

    def _run_openwakeword(self) -> None:
        """Detection using the OpenWakeWord library."""
        try:
            # Use hey_jarvis as wake word (sounds similar to "Hey Nova")
            # Available models: alexa, hey_mycroft, hey_jarvis, hey_rhasspy, timer, weather
            try:
                self._oww_model = OWWModel(
                    wakeword_models=["hey_jarvis"],
                    inference_framework="onnx",
                )
                logger.info("Loaded 'hey_jarvis' OpenWakeWord model (wake word proxy for Hey Nova).")
                logger.warning(
                    "Say 'Hey Jarvis' to activate NOVA (hey_nova model not available). "
                    "Or press Enter in terminal to trigger manually."
                )
            except Exception:
                self._oww_model = OWWModel(
                    wakeword_models=["alexa_v0.1"],
                    inference_framework="onnx",
                )
                logger.warning(
                    "Using 'alexa' model as wake word proxy. Say 'Alexa' to activate NOVA."
                )

            stream = self._pa.open(
                rate=SAMPLE_RATE,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=WAKEWORD_CHUNK_SIZE,
            )

            logger.info("OpenWakeWord stream open. Listening …")

            while not self._stop_event.is_set():
                if self._paused:
                    time.sleep(0.05)
                    continue

                try:
                    raw = stream.read(WAKEWORD_CHUNK_SIZE, exception_on_overflow=False)
                    audio_data = np.frombuffer(raw, dtype=np.int16)

                    prediction = self._oww_model.predict(audio_data)

                    # Check all model scores
                    for model_name, score in prediction.items():
                        if score >= self.threshold:
                            logger.info(
                                "Wake word detected! Model=%s Score=%.3f", model_name, score
                            )
                            self._trigger_wake()
                            # Brief cooldown after detection
                            time.sleep(0.5)
                            break
                except OSError as e:
                    logger.error("Audio stream error: %s", e)
                    break

            stream.stop_stream()
            stream.close()

        except Exception as e:
            logger.error("OpenWakeWord engine error: %s", e, exc_info=True)
            logger.info("Falling back to energy-based detector.")
            self._run_fallback()

    def _run_fallback(self) -> None:
        """
        Fallback detector: uses Vosk or simple energy + keyword matching.
        Listens to audio and checks transcription for the wake phrase.
        """
        try:
            from vosk import KaldiRecognizer, Model as VoskModel  # type: ignore
            import json

            vosk_model_path = "data/models/vosk-model-small-en-us"
            import os

            if not os.path.exists(vosk_model_path):
                logger.warning(
                    "Vosk model not found at %s. "
                    "Using pure energy-threshold fallback (manual trigger available).",
                    vosk_model_path,
                )
                self._run_energy_fallback()
                return

            vosk_model = VoskModel(vosk_model_path)
            recognizer = KaldiRecognizer(vosk_model, SAMPLE_RATE)

            stream = self._pa.open(
                rate=SAMPLE_RATE,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=WAKEWORD_CHUNK_SIZE,
            )

            logger.info("Vosk fallback stream open. Listening for '%s' …", WAKE_WORD)

            while not self._stop_event.is_set():
                if self._paused:
                    time.sleep(0.05)
                    continue

                try:
                    raw = stream.read(WAKEWORD_CHUNK_SIZE, exception_on_overflow=False)
                    if recognizer.AcceptWaveform(raw):
                        result = json.loads(recognizer.Result())
                        text = result.get("text", "").lower().strip()
                        if text and self._matches_wake_word(text):
                            logger.info("Wake word detected via Vosk: '%s'", text)
                            self._trigger_wake()
                            time.sleep(0.5)
                except OSError as e:
                    logger.error("Audio stream error: %s", e)
                    break

            stream.stop_stream()
            stream.close()

        except ImportError:
            logger.warning("Vosk not available. Using energy-threshold fallback.")
            self._run_energy_fallback()

    def _run_energy_fallback(self) -> None:
        """
        Minimal fallback: detect a loud sound (above energy threshold).
        Triggers on any sufficiently loud input — useful for testing without
        proper wake-word model.  Replace with proper model in production.
        """
        ENERGY_THRESHOLD = 3000
        TRIGGER_CHUNKS = 3  # Consecutive loud chunks required

        stream = self._pa.open(
            rate=SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=WAKEWORD_CHUNK_SIZE,
        )

        logger.warning(
            "⚠  Running ENERGY-ONLY fallback detector. "
            "Say 'Hey Nova' loudly or install OpenWakeWord for proper detection."
        )

        loud_count = 0
        while not self._stop_event.is_set():
            if self._paused:
                time.sleep(0.05)
                loud_count = 0
                continue

            try:
                raw = stream.read(WAKEWORD_CHUNK_SIZE, exception_on_overflow=False)
                audio_np = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
                rms = float(np.sqrt(np.mean(audio_np ** 2)))

                if rms > ENERGY_THRESHOLD:
                    loud_count += 1
                    if loud_count >= TRIGGER_CHUNKS:
                        logger.info("Energy wake trigger (RMS=%.0f)", rms)
                        self._trigger_wake()
                        loud_count = 0
                        time.sleep(1.0)
                else:
                    loud_count = 0

            except OSError as e:
                logger.error("Audio stream error: %s", e)
                break

        stream.stop_stream()
        stream.close()

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _matches_wake_word(text: str) -> bool:
        """Check if transcribed text contains the wake phrase."""
        wake_variants = [
            "hey nova",
            "hei nova",
            "hay nova",
            "hi nova",
            "hello nova",
            "okay nova",
            "ok nova",
        ]
        return any(variant in text for variant in wake_variants)

    def _trigger_wake(self) -> None:
        """Pause detector and fire the on_wake callback in a separate thread."""
        self.pause()
        threading.Thread(target=self._fire_callback, daemon=True).start()

    def _fire_callback(self) -> None:
        try:
            self.on_wake()
        except Exception as e:
            logger.error("Error in on_wake callback: %s", e, exc_info=True)
        finally:
            self.resume()

    def _cleanup_audio(self) -> None:
        try:
            if self._pa:
                self._pa.terminate()
                self._pa = None
        except Exception:
            pass
