"""
NOVA Assistant — Module Test Suite
====================================
Run individual module tests to verify everything works before
starting the full assistant.

Usage:
    python test_nova.py                 # run all tests
    python test_nova.py --test tts      # run only TTS test
    python test_nova.py --test llm      # run only LLM test
    python test_nova.py --test intent   # run intent classifier
    python test_nova.py --test memory   # run memory store/retrieve
    python test_nova.py --test search   # run web search
    python test_nova.py --test system   # run system controls
    python test_nova.py --test stt      # run STT (requires mic audio file)
"""

import argparse
import sys
import time
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

GREEN  = "\033[32m"
YELLOW = "\033[33m"
RED    = "\033[31m"
RESET  = "\033[0m"

def passed(name): print(f"  {GREEN}PASS{RESET}  {name}")
def failed(name, err): print(f"  {RED}FAIL{RESET}  {name}: {err}")
def section(name): print(f"\n── {name} {'─'*(50-len(name))}")


# ─────────────────────────────────────────────────────────────────────────────

def test_config():
    section("Config")
    try:
        from config.settings import ASSISTANT_NAME, OLLAMA_MODEL, STT_ENGINE
        assert ASSISTANT_NAME == "Nova"
        passed("settings loaded")
        print(f"       Model={OLLAMA_MODEL}, STT={STT_ENGINE}")
    except Exception as e:
        failed("settings", e)


def test_logger():
    section("Logger")
    try:
        from utils.logger import get_logger
        log = get_logger("test")
        log.info("Logger test message")
        passed("get_logger")
    except Exception as e:
        failed("get_logger", e)


def test_intent():
    section("Intent Router")
    try:
        from brain.intent_router import IntentRouter
        router = IntentRouter(llm=None)  # Rule-based only

        cases = [
            ("Open Chrome",            "open_app"),
            ("Close Spotify",          "close_app"),
            ("What time is it",        "tell_time"),
            ("increase volume",        "increase_volume"),
            ("decrease volume",        "decrease_volume"),
            ("mute",                   "mute_volume"),
            ("Play music",             "play_music"),
            ("Stop music",             "stop_music"),
            ("Search Python tutorials","web_search"),
            ("Search YouTube Arijit",  "youtube_search"),
            ("shutdown pc",            "shutdown_pc"),
            ("lock screen",            "lock_screen"),
            ("take screenshot",        "take_screenshot"),
            ("what is Python",         "conversation"),
        ]

        all_ok = True
        for text, expected_intent in cases:
            result = router.classify(text)
            actual = result.get("intent")
            if actual == expected_intent:
                passed(f"'{text}' → {actual}")
            else:
                failed(f"'{text}'", f"expected {expected_intent}, got {actual}")
                all_ok = False

        if all_ok:
            passed("All intent classification tests passed")
    except Exception as e:
        failed("IntentRouter", e)
        import traceback; traceback.print_exc()


def test_memory():
    section("Memory Store & Retrieval")
    try:
        from memory.store import MemoryStore
        from memory.retrieve import MemoryRetriever

        store = MemoryStore()
        retriever = MemoryRetriever()

        # Save facts
        store.save("user_name", "TestUser", category="profile")
        store.save("favorite_singer", "Arijit Singh", category="preference")
        store.save_conversation("user", "Play some music")
        store.save_conversation("assistant", "Playing music for you.")
        passed("MemoryStore.save()")

        # Retrieve exact
        name = retriever.get("user_name")
        assert name == "TestUser", f"Expected 'TestUser', got '{name}'"
        passed(f"MemoryRetriever.get('user_name') → '{name}'")

        singer = retriever.get("favorite_singer")
        assert singer == "Arijit Singh", f"Expected 'Arijit Singh', got '{singer}'"
        passed(f"MemoryRetriever.get('favorite_singer') → '{singer}'")

        # Retrieve conversations
        history = retriever.get_recent_conversations(2)
        assert len(history) >= 2, f"Expected >=2 turns, got {len(history)}"
        passed(f"get_recent_conversations() → {len(history)} turns")

        # Context builder
        ctx = retriever.get_context_for_prompt("music")
        passed(f"get_context_for_prompt() → {len(ctx)} chars")

        store.close()
        retriever.close()
    except Exception as e:
        failed("Memory", e)
        import traceback; traceback.print_exc()


def test_tts():
    section("Text-to-Speech")
    try:
        from tts.speaker import TTSSpeaker
        speaker = TTSSpeaker()
        print(f"       Engine: {speaker.engine}")
        speaker.speak("Hello! I am Nova. TTS is working correctly.")
        passed("TTSSpeaker.speak()")
        speaker.shutdown()
    except Exception as e:
        failed("TTSSpeaker", e)
        import traceback; traceback.print_exc()


def test_llm():
    section("LLM (Ollama)")
    try:
        from brain.llm import LLMEngine
        llm = LLMEngine()
        response = llm.chat("Say hello in one sentence.")
        assert response and len(response) > 0, "Empty response from LLM"
        passed(f"LLMEngine.chat() → '{response[:80]}'")
    except Exception as e:
        failed("LLMEngine", e)
        print("       → Make sure Ollama is running: ollama serve")


def test_search():
    section("Web Search")
    try:
        from tools.web_search import WebSearchEngine
        engine = WebSearchEngine()
        result = engine.search("Python programming language")
        assert result and len(result) > 10
        passed(f"WebSearchEngine.search() → '{result[:80]}'")
    except Exception as e:
        failed("WebSearchEngine", e)
        import traceback; traceback.print_exc()


def test_system():
    section("System Controls")
    try:
        from tools.system import SystemController
        ctrl = SystemController()

        time_str = ctrl.tell_time()
        assert "time" in time_str.lower() or "o'clock" in time_str.lower() or "AM" in time_str or "PM" in time_str
        passed(f"tell_time() → '{time_str}'")

        date_str = ctrl.tell_date()
        assert "today" in date_str.lower() or any(m in date_str for m in ["January","February","March","April","May","June","July","August","September","October","November","December"])
        passed(f"tell_date() → '{date_str}'")

        vol = ctrl.get_volume()
        if vol is not None:
            passed(f"get_volume() → {vol}%")
        else:
            passed("get_volume() → None (pycaw not available, fallback will be used)")
    except Exception as e:
        failed("SystemController", e)
        import traceback; traceback.print_exc()


def test_stt():
    section("Speech-to-Text (Whisper)")
    try:
        from speech.transcriber import SpeechTranscriber
        trans = SpeechTranscriber()
        print(f"       Engine: {trans.engine}")

        # Create a minimal test WAV (silence) to verify the transcriber loads
        import wave, struct, math
        test_wav = "data/audio/test_silence.wav"
        Path("data/audio").mkdir(parents=True, exist_ok=True)
        with wave.open(test_wav, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            # 1 second of silence
            wf.writeframes(b"\x00\x00" * 16000)

        result = trans.transcribe(test_wav)
        passed(f"SpeechTranscriber loaded and ran (result: '{result or '<empty — expected for silence>'}')")
    except Exception as e:
        failed("SpeechTranscriber", e)
        import traceback; traceback.print_exc()


def test_apps():
    section("App Controller")
    try:
        from tools.apps import AppController
        ctrl = AppController()
        # Resolve without actually launching
        resolved = ctrl._resolve_app_name("chrome")
        if resolved:
            passed(f"resolve 'chrome' → {resolved[0]}: {resolved[1]}")
        else:
            passed("resolve 'chrome' → not found (normal if Chrome not installed)")

        resolved2 = ctrl._resolve_app_name("notepad")
        passed(f"resolve 'notepad' → {resolved2}")
    except Exception as e:
        failed("AppController", e)


# ─────────────────────────────────────────────────────────────────────────────

ALL_TESTS = {
    "config":  test_config,
    "logger":  test_logger,
    "intent":  test_intent,
    "memory":  test_memory,
    "tts":     test_tts,
    "llm":     test_llm,
    "search":  test_search,
    "system":  test_system,
    "stt":     test_stt,
    "apps":    test_apps,
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NOVA module tests")
    parser.add_argument(
        "--test",
        choices=list(ALL_TESTS.keys()),
        default=None,
        help="Run a specific test (default: all)",
    )
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print("  NOVA Assistant — Test Suite")
    print(f"{'='*60}")

    if args.test:
        ALL_TESTS[args.test]()
    else:
        for name, fn in ALL_TESTS.items():
            try:
                fn()
            except Exception as e:
                failed(name, e)

    print(f"\n{'='*60}\n")
