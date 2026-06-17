"""
NOVA Assistant — Automated Setup Script
========================================
Run this once before starting NOVA for the first time.

Usage:
    python setup.py

What it does:
  1. Creates all required directories
  2. Installs Python dependencies
  3. Pre-downloads the Whisper model
  4. Verifies Ollama connectivity
  5. Verifies all imports
  6. Prints a final status report
"""

import subprocess
import sys
import os
from pathlib import Path

# Ensure we're in the right directory
NOVA_ROOT = Path(__file__).resolve().parent
os.chdir(NOVA_ROOT)

# Colour helpers
GREEN  = "\033[32m"
YELLOW = "\033[33m"
RED    = "\033[31m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def ok(msg):   print(f"  {GREEN}✓{RESET}  {msg}")
def warn(msg): print(f"  {YELLOW}⚠{RESET}  {msg}")
def fail(msg): print(f"  {RED}✗{RESET}  {msg}")
def info(msg): print(f"  ℹ  {msg}")
def header(msg): print(f"\n{BOLD}{msg}{RESET}")


# ─────────────────────────────────────────────────────────────────────────────
# Step 1: Directories
# ─────────────────────────────────────────────────────────────────────────────
def create_dirs():
    header("Step 1/5 — Creating directories")
    dirs = [
        "data/audio",
        "data/models/piper",
        "data/models/vosk-model-small-en-us",
        "data/chroma_db",
        "logs",
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
        ok(f"data/{d}" if not d.startswith("log") else d)


# ─────────────────────────────────────────────────────────────────────────────
# Step 2: Install dependencies
# ─────────────────────────────────────────────────────────────────────────────
def install_dependencies():
    header("Step 2/5 — Installing Python packages")
    info("Running: pip install -r requirements.txt")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt",
         "--quiet", "--no-warn-script-location"],
        capture_output=False,
    )
    if result.returncode == 0:
        ok("All packages installed.")
    else:
        warn(
            "Some packages failed to install. "
            "This may be fine if optional packages are skipped.\n"
            "  → See errors above."
        )


# ─────────────────────────────────────────────────────────────────────────────
# Step 3: Pre-download Whisper model
# ─────────────────────────────────────────────────────────────────────────────
def download_whisper():
    header("Step 3/5 — Pre-downloading Whisper model")
    try:
        from faster_whisper import WhisperModel  # type: ignore
        info("Downloading Whisper 'base' model (first run only, ~145 MB) …")
        model = WhisperModel("base", device="cpu", compute_type="int8")
        ok("Whisper 'base' model ready.")
        del model
    except ImportError:
        try:
            import whisper  # type: ignore
            info("Downloading Whisper 'base' model via openai-whisper …")
            model = whisper.load_model("base")
            ok("Whisper 'base' model ready.")
        except ImportError:
            warn(
                "Neither faster-whisper nor openai-whisper is installed. "
                "STT will not work until you install one:\n"
                "  pip install faster-whisper"
            )
    except Exception as e:
        warn(f"Could not download Whisper model: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Step 4: Check Ollama
# ─────────────────────────────────────────────────────────────────────────────
def check_ollama():
    header("Step 4/5 — Checking Ollama")
    try:
        import requests  # type: ignore
        resp = requests.get("http://localhost:11434/api/tags", timeout=5)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        if models:
            ok(f"Ollama running. Available models: {', '.join(models)}")
            if not any("llama3" in m or "mistral" in m or "qwen" in m for m in models):
                warn(
                    "No recommended model found. Pull one:\n"
                    "  ollama pull llama3\n"
                    "  ollama pull mistral"
                )
        else:
            warn(
                "Ollama is running but no models are pulled yet.\n"
                "  → Run: ollama pull llama3"
            )
    except Exception:
        warn(
            "Ollama is not running (or not installed).\n"
            "  1. Download from https://ollama.com\n"
            "  2. Run: ollama serve\n"
            "  3. Run: ollama pull llama3"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Step 5: Verify imports
# ─────────────────────────────────────────────────────────────────────────────
def verify_imports():
    header("Step 5/5 — Verifying imports")
    sys.path.insert(0, str(NOVA_ROOT))

    checks = [
        ("pyaudio",             "PyAudio (microphone)",     True),
        ("numpy",               "NumPy",                    True),
        ("requests",            "Requests (HTTP client)",   True),
        ("faster_whisper",      "faster-whisper (STT)",     False),
        ("whisper",             "openai-whisper (STT alt)", False),
        ("openwakeword",        "OpenWakeWord",             False),
        ("pyttsx3",             "pyttsx3 (TTS fallback)",   False),
        ("chromadb",            "ChromaDB (memory)",        False),
        ("duckduckgo_search",   "DuckDuckGo search",        False),
        ("pyautogui",           "PyAutoGUI (automation)",   False),
        ("keyboard",            "keyboard (media keys)",    False),
        ("pycaw",               "pycaw (volume control)",   False),
        ("sounddevice",         "sounddevice (playback)",   False),
    ]

    all_critical_ok = True
    for module, label, critical in checks:
        try:
            __import__(module)
            ok(label)
        except ImportError:
            if critical:
                fail(f"{label}  ← REQUIRED")
                all_critical_ok = False
            else:
                warn(f"{label}  (optional — limited functionality without it)")

    # Check NOVA modules
    nova_modules = [
        "config.settings",
        "utils.logger",
        "wakeword.detector",
        "speech.recorder",
        "speech.transcriber",
        "brain.llm",
        "brain.intent_router",
        "tools.apps",
        "tools.browser",
        "tools.music",
        "tools.system",
        "tools.web_search",
        "memory.store",
        "memory.retrieve",
        "tts.speaker",
    ]
    print()
    info("NOVA module checks:")
    for mod in nova_modules:
        try:
            __import__(mod)
            ok(mod)
        except Exception as e:
            fail(f"{mod}  — {e}")

    return all_critical_ok


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"\n{BOLD}{'='*60}")
    print("  NOVA Assistant — Setup")
    print(f"{'='*60}{RESET}")

    create_dirs()
    install_dependencies()
    download_whisper()
    check_ollama()
    critical_ok = verify_imports()

    print(f"\n{BOLD}{'='*60}")
    if critical_ok:
        print(f"  {GREEN}Setup complete!{RESET}")
        print(f"\n  To start NOVA:")
        print(f"    1. Ensure Ollama is running: {BOLD}ollama serve{RESET}")
        print(f"    2. Run: {BOLD}python main.py{RESET}")
    else:
        print(f"  {YELLOW}Setup finished with warnings.{RESET}")
        print(f"  Install missing required packages before running NOVA.")
    print(f"{BOLD}{'='*60}{RESET}\n")
