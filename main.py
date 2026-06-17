"""
NOVA Assistant — Module 10: Main Orchestrator
==============================================
Central event loop that wires all modules together.

Pipeline
--------
  Wake word detected
    → Record voice command
    → Transcribe speech to text
    → Retrieve relevant memories (context)
    → Classify intent
    → Execute action / call LLM
    → Store conversation in memory
    → Speak response back to user
    → Resume wake word listening

Run with:
    python main.py

Or with Ollama explicitly specified:
    python main.py --model mistral
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path
from typing import Optional

# ── Add project root to sys.path so all packages resolve correctly ─────────
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# ── Import NOVA modules ───────────────────────────────────────────────────
from config.settings import (
    ASSISTANT_NAME,
    CONVERSATION_HISTORY_LIMIT,
    MEMORY_ENGINE,
    OLLAMA_MODEL,
    STT_ENGINE,
    TTS_ENGINE,
    USER_NAME,
)
from utils.logger import get_logger

logger = get_logger(__name__)


class NOVAOrchestrator:
    """
    The NOVA assistant core.
    Initialises all subsystems and runs the main event loop.
    """

    def __init__(self, model: str = OLLAMA_MODEL) -> None:
        self.model = model
        self._running = False
        self._user_name = USER_NAME

        # Sub-system instances (lazy-initialised in _boot)
        self._wake_listener = None
        self._recorder = None
        self._transcriber = None
        self._llm = None
        self._intent_router = None
        self._memory_store = None
        self._memory_retriever = None
        self._speaker = None

        # Tool controllers
        self._app_ctrl = None
        self._browser_ctrl = None
        self._music_ctrl = None
        self._system_ctrl = None
        self._web_search = None

    # ── Boot ──────────────────────────────────────────────────────────────

    def _boot(self) -> None:
        """Initialise every subsystem and log status."""
        logger.info("=" * 60)
        logger.info("  NOVA Assistant — Booting …")
        logger.info("=" * 60)

        # Memory (init first — other modules may read user name)
        logger.info("[1/9] Initialising memory …")
        from memory.store import MemoryStore
        from memory.retrieve import MemoryRetriever
        self._memory_store = MemoryStore()
        self._memory_retriever = MemoryRetriever()

        # Load persisted user name
        saved_name = self._memory_retriever.get_user_name()
        if saved_name:
            self._user_name = saved_name
            logger.info("Remembered user name: %s", self._user_name)

        # TTS (boot early so we can greet the user)
        logger.info("[2/9] Initialising TTS …")
        from tts.speaker import TTSSpeaker
        self._speaker = TTSSpeaker()

        # LLM
        logger.info("[3/9] Connecting to Ollama LLM (%s) …", self.model)
        from brain.llm import LLMEngine
        self._llm = LLMEngine(model=self.model)

        # Intent router
        logger.info("[4/9] Initialising intent router …")
        from brain.intent_router import IntentRouter
        self._intent_router = IntentRouter(llm=self._llm)

        # STT
        logger.info("[5/9] Loading STT engine (%s) …", STT_ENGINE)
        from speech.transcriber import SpeechTranscriber
        self._transcriber = SpeechTranscriber()

        # Recorder
        logger.info("[6/9] Initialising recorder …")
        from speech.recorder import VoiceRecorder
        self._recorder = VoiceRecorder()

        # Wake word listener
        logger.info("[7/9] Starting wake word detection …")
        from wakeword.listener import WakeWordListener
        self._wake_listener = WakeWordListener()

        # Tool controllers
        logger.info("[8/9] Loading tool controllers …")
        from tools.apps import AppController
        from tools.browser import BrowserController
        from tools.music import MusicController
        from tools.system import SystemController
        from tools.web_search import WebSearchEngine
        self._app_ctrl = AppController()
        self._browser_ctrl = BrowserController()
        self._music_ctrl = MusicController()
        self._system_ctrl = SystemController()
        self._web_search = WebSearchEngine()

        logger.info("[9/9] All systems ready.")
        logger.info("=" * 60)

    # ── Main loop ─────────────────────────────────────────────────────────

    def run(self) -> None:
        """Start NOVA — blocks until shutdown is requested."""
        self._boot()
        self._running = True

        # Greet user
        greeting = self._build_greeting()
        logger.info("NOVA: %s", greeting)
        self._speaker.speak(greeting)

        # Start wake word detection
        self._wake_listener.start()
        logger.info("Listening for wake word: 'Hey Nova' …")
        print(f"\n{'='*60}")
        print(f"  {ASSISTANT_NAME} is ready!  Say 'Hey Nova' to begin.")
        print(f"{'='*60}\n")

        try:
            while self._running:
                # Block here until wake word is detected
                detected = self._wake_listener.wait_for_wake(timeout=1.0)
                if detected and self._running:
                    self._handle_wake()
        except KeyboardInterrupt:
            pass
        finally:
            self._shutdown()

    # ── Wake word handler ─────────────────────────────────────────────────

    def _handle_wake(self) -> None:
        """Full pipeline: record → transcribe → intent → action → speak."""
        logger.info("─── Wake word detected — starting command pipeline ───")

        # Play activation chime / acknowledgement
        self._speaker.speak("Yes?")

        # ── Step 1: Record voice command ──────────────────────────────────
        audio_path = self._recorder.record()
        if not audio_path:
            self._speaker.speak("I didn't hear anything. Please try again.")
            return

        # ── Step 2: Speech-to-text ────────────────────────────────────────
        user_text = self._transcriber.transcribe(audio_path)
        if not user_text:
            self._speaker.speak(
                "Sorry, I couldn't understand that. Could you please repeat?"
            )
            return

        logger.info("User said: '%s'", user_text)
        print(f"\n👤 You: {user_text}")

        # ── Step 3: Retrieve relevant memory context ──────────────────────
        memory_context = self._memory_retriever.get_context_for_prompt(user_text)

        # ── Step 4: Classify intent ───────────────────────────────────────
        intent_data = self._intent_router.classify(user_text)
        intent = intent_data.get("intent", "conversation")
        logger.info("Intent: %s | Data: %s", intent, intent_data)

        # ── Step 5: Execute action ────────────────────────────────────────
        response = self._execute_intent(intent, intent_data, user_text, memory_context)

        # ── Step 6: Store in memory ───────────────────────────────────────
        self._memory_store.save_conversation("user", user_text)
        self._memory_store.save_conversation("assistant", response)

        # ── Step 7: Speak response ────────────────────────────────────────
        logger.info("NOVA: %s", response)
        print(f"🤖 Nova: {response}\n")
        self._speaker.speak(response)

    # ── Intent executor ───────────────────────────────────────────────────

    def _execute_intent(
        self,
        intent: str,
        data: dict,
        original_text: str,
        memory_context: str,
    ) -> str:
        """Route the classified intent to the correct action handler."""

        # ── Time / Date ───────────────────────────────────────────────────
        if intent == "tell_time":
            return self._system_ctrl.tell_time()

        if intent == "tell_date":
            return self._system_ctrl.tell_date()

        # ── Volume ────────────────────────────────────────────────────────
        if intent == "increase_volume":
            return self._system_ctrl.increase_volume()

        if intent == "decrease_volume":
            return self._system_ctrl.decrease_volume()

        if intent == "mute_volume":
            return self._system_ctrl.mute_volume()

        if intent == "unmute_volume":
            return self._system_ctrl.unmute_volume()

        if intent == "set_volume":
            level = self._extract_number(data.get("level", "50"), default=50)
            return self._system_ctrl.set_volume(level)

        # ── Music ─────────────────────────────────────────────────────────
        if intent == "play_music":
            song = data.get("song", "")
            return self._music_ctrl.play_music(song)

        if intent in ("stop_music",):
            return self._music_ctrl.stop_music()

        if intent == "pause_music":
            return self._music_ctrl.pause_music()

        # ── Applications ──────────────────────────────────────────────────
        if intent == "open_app":
            app = data.get("app", "")
            if not app:
                return "Which application would you like me to open?"
            return self._app_ctrl.open_app(app)

        if intent == "close_app":
            app = data.get("app", "")
            if not app:
                return "Which application would you like me to close?"
            return self._app_ctrl.close_app(app)

        # ── Browser ───────────────────────────────────────────────────────
        if intent == "open_browser":
            return self._browser_ctrl.open_browser()

        if intent == "web_search":
            query = data.get("query", original_text)
            # Try to get a quick answer first
            quick = self._web_search.get_quick_answer(query)
            if quick:
                return quick
            return self._web_search.search(query)

        if intent == "youtube_search":
            query = data.get("query", original_text)
            return self._browser_ctrl.search_youtube(query)

        # ── System controls ───────────────────────────────────────────────
        if intent == "shutdown_pc":
            return self._system_ctrl.shutdown(delay=5)

        if intent == "restart_pc":
            return self._system_ctrl.restart(delay=5)

        if intent == "lock_screen":
            return self._system_ctrl.lock_screen()

        if intent == "take_screenshot":
            return self._system_ctrl.take_screenshot()

        # ── Memory ────────────────────────────────────────────────────────
        if intent == "remember_fact":
            fact = data.get("fact", "")
            if fact:
                # Extract key from the fact
                key = self._extract_memory_key(fact)
                self._memory_store.save(key, fact, category="fact")
                return f"Got it! I'll remember that {fact}."
            return "What would you like me to remember?"

        if intent == "recall_memory":
            key = data.get("key", "").strip()
            if key:
                value = self._memory_retriever.get(key.replace(" ", "_"))
                if value:
                    return f"I remember: {value}"
                # Try semantic search
                results = self._memory_retriever.search(key)
                if results:
                    return f"I found this: {results[0].get('value', 'nothing')}"
            return "I don't have that information saved."

        # ── Conversation (default) ────────────────────────────────────────
        return self._chat_with_llm(original_text, memory_context)

    # ── LLM conversation ──────────────────────────────────────────────────

    def _chat_with_llm(self, user_text: str, memory_context: str) -> str:
        """Send text to LLM and return spoken-friendly response."""
        return self._llm.chat(
            user_message=user_text,
            context=memory_context if memory_context else None,
            include_history=True,
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    def _build_greeting(self) -> str:
        import datetime
        hour = datetime.datetime.now().hour
        if 5 <= hour < 12:
            period = "morning"
        elif 12 <= hour < 17:
            period = "afternoon"
        elif 17 <= hour < 21:
            period = "evening"
        else:
            period = "night"

        name_part = f", {self._user_name}" if self._user_name != "User" else ""
        return (
            f"Good {period}{name_part}! I'm {ASSISTANT_NAME}, "
            f"your personal assistant. How can I help you today?"
        )

    @staticmethod
    def _extract_number(text: str, default: int = 50) -> int:
        """Extract the first integer from a string."""
        import re
        match = re.search(r"\d+", str(text))
        return int(match.group()) if match else default

    @staticmethod
    def _extract_memory_key(fact: str) -> str:
        """
        Derive a short memory key from a fact sentence.
        e.g. "my favorite singer is Arijit" → "favorite_singer"
        """
        import re
        fact_lower = fact.lower()
        patterns = [
            (r"my name is", "user_name"),
            (r"i am (\w+)", "user_name"),
            (r"favorite\s+(\w+)", "favorite_{0}"),
            (r"i like\s+(\w+)", "preference_{0}"),
            (r"i love\s+(\w+)", "preference_{0}"),
            (r"i\s+(?:work|live)\s+at\s+(\w+)", "location_{0}"),
        ]
        for pattern, key_template in patterns:
            match = re.search(pattern, fact_lower)
            if match:
                if "{0}" in key_template and match.lastindex:
                    return key_template.format(match.group(1))
                return key_template

        # Fallback: use first 3 words as key
        words = re.sub(r"[^a-z\s]", "", fact_lower).split()[:3]
        return "_".join(words) if words else "fact"

    # ── Shutdown ──────────────────────────────────────────────────────────

    def _shutdown(self) -> None:
        """Cleanly shut down all subsystems."""
        logger.info("Shutting down NOVA …")
        self._running = False

        try:
            if self._wake_listener:
                self._wake_listener.stop()
        except Exception:
            pass

        try:
            if self._speaker:
                self._speaker.speak("Goodbye! See you next time.")
                time.sleep(2)
                self._speaker.shutdown()
        except Exception:
            pass

        try:
            if self._memory_store:
                self._memory_store.close()
            if self._memory_retriever:
                self._memory_retriever.close()
        except Exception:
            pass

        logger.info("NOVA shut down cleanly.")
        print("\n👋 NOVA shut down. Goodbye!\n")


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="NOVA — Offline-First AI Voice Assistant",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--model",
        default=OLLAMA_MODEL,
        help="Ollama model name to use (e.g. llama3, mistral, qwen)",
    )
    parser.add_argument(
        "--no-wake",
        action="store_true",
        help="Skip wake word; immediately start listening (useful for testing)",
    )
    parser.add_argument(
        "--text",
        type=str,
        default=None,
        help="Directly process a text command (bypasses microphone entirely)",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    nova = NOVAOrchestrator(model=args.model)

    # Direct text mode (for testing without microphone)
    if args.text:
        nova._boot()
        intent_data = nova._intent_router.classify(args.text)
        intent = intent_data.get("intent", "conversation")
        memory_context = nova._memory_retriever.get_context_for_prompt(args.text)
        response = nova._execute_intent(intent, intent_data, args.text, memory_context)
        print(f"\n🤖 Nova: {response}\n")
        nova._speaker.speak(response)
        time.sleep(3)   # Let TTS finish
        nova._speaker.shutdown()
        return

    # Normal voice loop
    # Register SIGINT handler for clean Ctrl+C shutdown
    def _sig_handler(sig, frame):
        print("\n\nInterrupt received — shutting down …")
        nova._running = False

    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)

    nova.run()


if __name__ == "__main__":
    main()
