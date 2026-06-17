"""
NOVA Assistant — Module 3: Speech-to-Text Transcriber
======================================================
Converts a recorded WAV file into text.

Supported engines:
  • Whisper  (OpenAI Whisper via faster-whisper or whisper package)
  • Vosk     (offline, lightweight)

Both engines run 100 % locally with no internet connection.
Language support: English, Hindi, Hinglish (auto-detected or forced).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from config.settings import (
    STT_ENGINE,
    TEMP_AUDIO_FILE,
    VOSK_MODEL_PATH,
    WHISPER_LANGUAGE,
    WHISPER_MODEL_SIZE,
)
from utils.logger import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Engine loader helpers
# ─────────────────────────────────────────────────────────────────────────────

def _load_whisper_model():
    """Try faster-whisper first (faster), then fall back to openai-whisper."""
    try:
        from faster_whisper import WhisperModel  # type: ignore

        logger.info("Using faster-whisper (CTranslate2) engine.")
        model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device="cpu",
            compute_type="int8",
        )
        return ("faster_whisper", model)
    except ImportError:
        pass

    try:
        import whisper  # type: ignore

        logger.info("Using openai-whisper engine.")
        model = whisper.load_model(WHISPER_MODEL_SIZE)
        return ("openai_whisper", model)
    except ImportError:
        raise ImportError(
            "No Whisper implementation found. "
            "Install with: pip install faster-whisper  (recommended)  "
            "OR: pip install openai-whisper"
        )


def _load_vosk_model():
    """Load Vosk model from configured path."""
    try:
        from vosk import KaldiRecognizer, Model  # type: ignore

        if not os.path.exists(VOSK_MODEL_PATH):
            raise FileNotFoundError(
                f"Vosk model not found at '{VOSK_MODEL_PATH}'. "
                "Download a model from https://alphacephei.com/vosk/models "
                "and extract it to the path above."
            )
        model = Model(VOSK_MODEL_PATH)
        logger.info("Vosk model loaded from %s", VOSK_MODEL_PATH)
        return model
    except ImportError:
        raise ImportError(
            "Vosk not installed. Install with: pip install vosk"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Transcriber class
# ─────────────────────────────────────────────────────────────────────────────

class SpeechTranscriber:
    """
    Transcribes a WAV audio file to text using Whisper or Vosk.

    Usage
    -----
    transcriber = SpeechTranscriber()
    text = transcriber.transcribe("path/to/audio.wav")
    print(text)  # → "Play my favorite song"
    """

    def __init__(self, engine: str = STT_ENGINE) -> None:
        self.engine = engine.lower()
        self._whisper_engine_type: Optional[str] = None
        self._whisper_model = None
        self._vosk_model = None

        self._initialize()

    def _initialize(self) -> None:
        """Load the selected STT engine."""
        if self.engine == "whisper":
            try:
                self._whisper_engine_type, self._whisper_model = _load_whisper_model()
                logger.info(
                    "Whisper STT ready (model=%s, engine=%s)",
                    WHISPER_MODEL_SIZE,
                    self._whisper_engine_type,
                )
            except ImportError as e:
                logger.warning("%s — falling back to Vosk.", e)
                self.engine = "vosk"

        if self.engine == "vosk":
            try:
                self._vosk_model = _load_vosk_model()
            except (ImportError, FileNotFoundError) as e:
                logger.error("Vosk engine unavailable: %s", e)
                raise RuntimeError(
                    "No STT engine available. "
                    "Install faster-whisper (recommended): pip install faster-whisper"
                ) from e

    # ── Public API ────────────────────────────────────────────────────────

    def transcribe(
        self,
        audio_path: str = TEMP_AUDIO_FILE,
        language: Optional[str] = WHISPER_LANGUAGE,
    ) -> str:
        """
        Transcribe an audio file to text.

        Args:
            audio_path: Path to a WAV (or MP3/FLAC for Whisper) file.
            language:   ISO language code ("en", "hi") or None for auto-detect.

        Returns:
            Transcribed text string, or empty string on failure.
        """
        if not Path(audio_path).exists():
            logger.error("Audio file not found: %s", audio_path)
            return ""

        logger.info("Transcribing '%s' with %s …", audio_path, self.engine)

        if self.engine == "whisper":
            return self._transcribe_whisper(audio_path, language)
        elif self.engine == "vosk":
            return self._transcribe_vosk(audio_path)
        else:
            logger.error("Unknown STT engine: %s", self.engine)
            return ""

    # ── Whisper transcription ─────────────────────────────────────────────

    def _transcribe_whisper(
        self, audio_path: str, language: Optional[str]
    ) -> str:
        try:
            if self._whisper_engine_type == "faster_whisper":
                return self._transcribe_faster_whisper(audio_path, language)
            else:
                return self._transcribe_openai_whisper(audio_path, language)
        except Exception as e:
            logger.error("Whisper transcription error: %s", e, exc_info=True)
            return ""

    def _transcribe_faster_whisper(
        self, audio_path: str, language: Optional[str]
    ) -> str:
        """Transcribe using faster-whisper (CTranslate2)."""
        segments, info = self._whisper_model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            vad_filter=True,           # Remove silence automatically
            vad_parameters={"min_silence_duration_ms": 500},
        )
        detected_lang = info.language if info else "unknown"
        text = " ".join(segment.text.strip() for segment in segments)
        text = text.strip()
        logger.info(
            "Whisper transcribed (lang=%s, prob=%.2f): '%s'",
            detected_lang,
            info.language_probability if info else 0,
            text,
        )
        return text

    def _transcribe_openai_whisper(
        self, audio_path: str, language: Optional[str]
    ) -> str:
        """Transcribe using openai-whisper."""
        import whisper  # type: ignore

        kwargs = {}
        if language:
            kwargs["language"] = language
        result = self._whisper_model.transcribe(audio_path, **kwargs)
        text = result.get("text", "").strip()
        logger.info("OpenAI Whisper transcribed: '%s'", text)
        return text

    # ── Vosk transcription ────────────────────────────────────────────────

    def _transcribe_vosk(self, audio_path: str) -> str:
        """Transcribe using the Vosk engine (reads WAV file directly)."""
        import json
        import wave

        from vosk import KaldiRecognizer  # type: ignore

        try:
            with wave.open(audio_path, "rb") as wf:
                if wf.getsampwidth() != 2:
                    raise ValueError("Vosk requires 16-bit PCM audio.")
                rate = wf.getframerate()
                rec = KaldiRecognizer(self._vosk_model, rate)
                rec.SetWords(True)

                results = []
                while True:
                    data = wf.readframes(4000)
                    if not data:
                        break
                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        results.append(res.get("text", ""))

                final = json.loads(rec.FinalResult())
                results.append(final.get("text", ""))

            text = " ".join(r for r in results if r).strip()
            logger.info("Vosk transcribed: '%s'", text)
            return text

        except Exception as e:
            logger.error("Vosk transcription error: %s", e, exc_info=True)
            return ""
