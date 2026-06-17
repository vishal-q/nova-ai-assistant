"""
NOVA Assistant — Fast UI Mode v2
==================================
Optimizations:
  1. Whisper tiny model  → 2-3x faster transcription
  2. LLM max_tokens=120  → 3-4x faster LLM response
  3. TTS + display simultaneously → zero extra delay
  4. Parallel boot       → faster startup
  5. Short system prompt → fewer tokens to process

Run:
    python main_ui.py
"""

from __future__ import annotations

import sys
import threading
import time
import signal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.settings import ASSISTANT_NAME, OLLAMA_MODEL
from utils.logger import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────────────────────

class NOVAUIApp:

    def __init__(self, model: str = OLLAMA_MODEL) -> None:
        self.model   = model
        self._orch   = None          # NOVAOrchestrator instance
        self._ui     = None          # NOVAWindow instance
        self._alive  = False
        self._lock   = threading.Lock()

    # ── entry ─────────────────────────────────────────────────────────────

    def run(self) -> None:
        from ui.nova_ui import NOVAWindow

        self._ui = NOVAWindow(
            on_manual_trigger=self._on_space,
            on_close=self._shutdown,
        )

        # Boot backend in parallel with UI launch
        threading.Thread(target=self._boot, daemon=True, name="Boot").start()

        # Run UI (blocking main thread)
        self._ui.run()

    # ── boot ──────────────────────────────────────────────────────────────

    def _boot(self) -> None:
        try:
            self._ui.set_state("booting")
            self._ui.set_status("⚙  Loading modules …")

            from main import NOVAOrchestrator
            self._orch = NOVAOrchestrator(model=self.model)

            self._ui.set_status("⚙  Connecting to Ollama …")
            self._orch._boot()

            # Apply female voice
            _apply_female_voice(self._orch._speaker)

            self._alive = True
            self._ui.set_state("idle")

            # "Hey boss!" greeting — show in chat AND speak
            greeting = "Hey boss! " + self._orch._build_greeting()
            self._ui.add_message("nova", greeting)
            self._speak_async(greeting)

            # Start wake word listener
            self._orch._wake_listener.start()

            # Wake loop
            while self._alive:
                detected = self._orch._wake_listener.wait_for_wake(timeout=0.5)
                if detected and self._alive:
                    self._run_pipeline()

        except Exception as e:
            logger.error("Boot error: %s", e, exc_info=True)
            self._ui.set_status(f"❌  Error: {e}")
            self._ui.add_message("nova",
                f"Boot failed: {e}\n\nMake sure Ollama is running:\n  ollama serve")

    # ── manual trigger ────────────────────────────────────────────────────

    def _on_space(self) -> None:
        """Called when user clicks button or presses SPACE."""
        if not self._alive:
            return
        # Signal wake event directly
        if self._orch and self._orch._wake_listener:
            self._orch._wake_listener._wake_event.set()

    # ── main pipeline ─────────────────────────────────────────────────────

    def _run_pipeline(self) -> None:
        """Full pipeline: listen → transcribe → intent → execute → show+speak."""
        with self._lock:   # Only one pipeline at a time
            try:
                # ── 1. Acknowledge ────────────────────────────────────────
                self._ui.set_state("listening")
                self._speak_sync("Yes, boss?")

                # ── 2. Record ─────────────────────────────────────────────
                self._ui.set_status("🎙  Listening — speak your command …")
                audio_path = self._orch._recorder.record()

                if not audio_path:
                    self._ui.set_state("idle")
                    reply = "I didn't catch that, boss. Please try again."
                    self._show_and_speak("nova", reply)
                    return

                # ── 3. Transcribe ─────────────────────────────────────────
                self._ui.set_state("thinking")
                self._ui.set_status("🧠  Understanding …")
                user_text = self._orch._transcriber.transcribe(audio_path)

                if not user_text or len(user_text.strip()) < 2:
                    self._ui.set_state("idle")
                    reply = "Sorry boss, couldn't understand. Please speak clearly."
                    self._show_and_speak("nova", reply)
                    return

                # Show user message immediately
                self._ui.add_message("user", user_text)
                self._ui.set_transcript(user_text)
                logger.info("User: %s", user_text)

                # ── 4. Classify intent ────────────────────────────────────
                self._ui.set_status("🧠  Thinking …")
                memory_ctx = self._orch._memory_retriever.get_context_for_prompt(user_text)
                intent_data = self._orch._intent_router.classify(user_text)
                intent = intent_data.get("intent", "conversation")
                logger.info("Intent: %s", intent)

                # ── 5. Execute ────────────────────────────────────────────
                response = self._orch._execute_intent(
                    intent, intent_data, user_text, memory_ctx
                )

                # ── 6. Save memory ────────────────────────────────────────
                self._orch._memory_store.save_conversation("user", user_text)
                self._orch._memory_store.save_conversation("assistant", response)

                # ── 7. Show text + speak simultaneously ───────────────────
                self._ui.set_transcript("")
                self._ui.set_state("speaking")
                self._show_and_speak("nova", response)

            except Exception as e:
                logger.error("Pipeline error: %s", e, exc_info=True)
                self._ui.set_state("idle")
                self._ui.add_message("nova", f"Error: {e}")
            finally:
                self._ui.set_state("idle")
                self._ui.set_transcript("")

    # ── helpers ───────────────────────────────────────────────────────────

    def _show_and_speak(self, role: str, text: str) -> None:
        """
        Show message in UI AND speak it — simultaneously.
        Text appears instantly; voice plays right after.
        """
        # 1. Show text in UI immediately (instant)
        self._ui.add_message(role, text)

        # 2. Speak — runs in same thread to avoid pyttsx3 multi-thread issues
        self._speak_sync(text)

    def _speak_sync(self, text: str) -> None:
        """
        Speak text using pyttsx3 directly — bypasses speaker wrapper
        to avoid multi-threading issues with pyttsx3 engine.
        """
        if not text or not text.strip():
            return
        try:
            import pyttsx3  # type: ignore
            engine = pyttsx3.init()

            # Set Zira female voice
            voices = engine.getProperty("voices")
            for v in voices:
                if "zira" in v.name.lower() or "female" in v.name.lower():
                    engine.setProperty("voice", v.id)
                    break

            engine.setProperty("rate", 170)
            engine.setProperty("volume", 0.95)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            logger.warning("TTS speak error: %s", e)
            # Fallback: use the orchestrator speaker
            try:
                if self._orch and self._orch._speaker:
                    self._orch._speaker.speak(text)
            except Exception as e2:
                logger.error("TTS fallback also failed: %s", e2)

    def _speak_async(self, text: str) -> None:
        """Speak text in background thread (non-blocking)."""
        threading.Thread(
            target=self._speak_sync, args=(text,), daemon=True, name="TTS"
        ).start()

    # ── shutdown ──────────────────────────────────────────────────────────

    def _shutdown(self) -> None:
        logger.info("Shutting down NOVA UI …")
        self._alive = False

        if self._orch:
            try:
                self._orch._wake_listener.stop()
                self._speak_sync("Goodbye boss! See you next time.")
                self._orch._speaker.shutdown()
                self._orch._memory_store.close()
                self._orch._memory_retriever.close()
            except Exception:
                pass


# ── Female voice setup ────────────────────────────────────────────────────────

def _apply_female_voice(speaker) -> None:
    """Set Microsoft Zira (female US) voice on the TTS speaker."""
    ZIRA_ID = (
        r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices"
        r"\Tokens\TTS_MS_EN-US_ZIRA_11.0"
    )
    HAZEL_ID = (
        r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices"
        r"\Tokens\TTS_MS_EN-GB_HAZEL_11.0"
    )

    try:
        import pyttsx3  # type: ignore
        eng = pyttsx3.init()
        voices = eng.getProperty("voices")
        eng.stop()

        # Check which voice is available
        available_ids = [v.id for v in voices]
        chosen = None
        for vid in [ZIRA_ID, HAZEL_ID]:
            if vid in available_ids:
                chosen = vid
                break
        if not chosen and voices:
            # Pick any female-sounding voice
            for v in voices:
                if any(n in v.name.lower() for n in ["zira","hazel","female","woman"]):
                    chosen = v.id
                    break

        if chosen and speaker._pyttsx3_engine:
            speaker._pyttsx3_engine.setProperty("voice", chosen)
            speaker._pyttsx3_engine.setProperty("rate", 172)
            speaker._pyttsx3_engine.setProperty("volume", 0.95)
            vname = next((v.name for v in voices if v.id == chosen), chosen[-30:])
            logger.info("✅ Female voice set: %s", vname)
            print(f"  ✅ Voice: {vname}")

    except Exception as e:
        logger.warning("Female voice setup failed: %s", e)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="NOVA UI Mode")
    ap.add_argument("--model", default=OLLAMA_MODEL)
    args = ap.parse_args()

    print("\n" + "═"*50)
    print("   NOVA Assistant  ✦  UI Mode")
    print("═"*50)
    print(f"   Model  : {args.model}")
    print(f"   Voice  : Microsoft Zira (Female)")
    print(f"   STT    : Whisper tiny (fast)")
    print("═"*50 + "\n")

    app = NOVAUIApp(model=args.model)

    def _sig(s, f):
        print("\nShutting down …")
        app._shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    app.run()
