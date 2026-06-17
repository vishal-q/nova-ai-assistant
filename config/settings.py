"""
NOVA Assistant - Global Configuration Settings
===============================================
Central configuration file for all NOVA modules.
Adjust these settings to match your system setup.
"""

import os
from pathlib import Path

# ─────────────────────────────────────────────
# BASE PATHS
# ─────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
AUDIO_DIR = DATA_DIR / "audio"
MODELS_DIR = DATA_DIR / "models"
LOG_DIR = BASE_DIR / "logs"

# Ensure directories exist
for _dir in [DATA_DIR, AUDIO_DIR, MODELS_DIR, LOG_DIR]:
    _dir.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────
# WAKE WORD SETTINGS
# ─────────────────────────────────────────────
WAKE_WORD = "hey nova"  # Custom model trained!
# CUSTOM_HEY_NOVA_MODEL = True
WAKE_WORD_THRESHOLD = 0.5          # Detection sensitivity (0.0 – 1.0)
WAKE_WORD_MODEL = "hey_nova"       # OpenWakeWord model name
WAKEWORD_CHUNK_SIZE = 1280         # Audio chunk size for wake word detection

# ─────────────────────────────────────────────
# MICROPHONE / AUDIO SETTINGS
# ─────────────────────────────────────────────
SAMPLE_RATE = 16000                # Hz – required by Whisper & Vosk
CHANNELS = 1                       # Mono
CHUNK_SIZE = 1024
SILENCE_THRESHOLD = 500            # RMS threshold for silence detection
SILENCE_DURATION = 2.0             # Seconds of silence before stopping recording
MAX_RECORD_SECONDS = 30            # Maximum recording length
TEMP_AUDIO_FILE = str(AUDIO_DIR / "temp_command.wav")

# ─────────────────────────────────────────────
# SPEECH RECOGNITION (STT) SETTINGS
# ─────────────────────────────────────────────
STT_ENGINE = "whisper"             # Options: "whisper" | "vosk"
WHISPER_MODEL_SIZE = "tiny"        # tiny = fastest, base = balanced, small = accurate
WHISPER_LANGUAGE = "en"           # Force English for faster decode (no language detection)
VOSK_MODEL_PATH = str(MODELS_DIR / "vosk-model-small-en-us")

# ─────────────────────────────────────────────
# LOCAL LLM (OLLAMA) SETTINGS
# ─────────────────────────────────────────────
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3"            # Model name pulled in Ollama
OLLAMA_TIMEOUT = 120               # Increased timeout for slow machines
LLM_TEMPERATURE = 0.5             # Lower = faster + more focused responses
LLM_MAX_TOKENS = 100              # Short answers = much faster TTS + display
LLM_CONTEXT_WINDOW = 2048         # Smaller context = faster inference

# ─────────────────────────────────────────────
# TEXT-TO-SPEECH (TTS) SETTINGS
# ─────────────────────────────────────────────
TTS_ENGINE = "piper"               # Options: "piper" | "coqui" | "gtts_offline"
PIPER_MODEL = "en_US-lessac-medium"
PIPER_EXECUTABLE = "piper"         # Path to piper binary or just "piper" if in PATH
PIPER_MODELS_DIR = str(MODELS_DIR / "piper")
TTS_SPEED = 1.0
TTS_OUTPUT_FILE = str(AUDIO_DIR / "tts_output.wav")

# ─────────────────────────────────────────────
# MEMORY SETTINGS
# ─────────────────────────────────────────────
MEMORY_ENGINE = "chromadb"         # Options: "chromadb" | "sqlite"
CHROMA_DB_PATH = str(DATA_DIR / "chroma_db")
SQLITE_DB_PATH = str(DATA_DIR / "nova_memory.db")
MEMORY_COLLECTION_NAME = "nova_conversations"
MAX_MEMORY_RESULTS = 5             # Number of relevant memories to retrieve
CONVERSATION_HISTORY_LIMIT = 6    # Fewer history = faster LLM responses

# ─────────────────────────────────────────────
# WEB SEARCH SETTINGS
# ─────────────────────────────────────────────
WEB_SEARCH_MAX_RESULTS = 5
WEB_SEARCH_REGION = "in-en"        # India English region for DuckDuckGo

# ─────────────────────────────────────────────
# APPLICATION PATHS (Windows defaults)
# ─────────────────────────────────────────────
APP_PATHS = {
    "chrome":       r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "firefox":      r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "notepad":      "notepad.exe",
    "calculator":   "calc.exe",
    "explorer":     "explorer.exe",
    "vscode":       r"C:\Users\{username}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "spotify":      r"C:\Users\{username}\AppData\Roaming\Spotify\Spotify.exe",
    "vlc":          r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "word":         r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel":        r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
    "powerpoint":   r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
    "paint":        "mspaint.exe",
    "cmd":          "cmd.exe",
    "powershell":   "powershell.exe",
    "taskmgr":      "taskmgr.exe",
    "settings":     "ms-settings:",
}

# Replace {username} placeholder
_username = os.environ.get("USERNAME", "User")
APP_PATHS = {k: v.replace("{username}", _username) for k, v in APP_PATHS.items()}

# ─────────────────────────────────────────────
# LOGGING SETTINGS
# ─────────────────────────────────────────────
LOG_LEVEL = "INFO"                 # DEBUG | INFO | WARNING | ERROR
LOG_FILE = str(LOG_DIR / "nova.log")
LOG_MAX_BYTES = 5 * 1024 * 1024   # 5 MB
LOG_BACKUP_COUNT = 3

# ─────────────────────────────────────────────
# ASSISTANT PERSONALITY
# ─────────────────────────────────────────────
ASSISTANT_NAME = "Nova"
USER_NAME = "User"                 # Will be updated from memory

SYSTEM_PROMPT = f"""You are {ASSISTANT_NAME}, a smart AI voice assistant running offline.
Rules:
- Reply in 1-3 SHORT sentences only. Never more.
- No markdown, no bullet points, no lists.
- Be direct, friendly and conversational.
- Always address the user as 'boss'.
- Speak like a helpful friend, not a textbook.
- Support English, Hindi, and Hinglish naturally."""

# ─────────────────────────────────────────────
# INTENT CLASSIFICATION
# ─────────────────────────────────────────────
SUPPORTED_INTENTS = [
    "play_music",
    "stop_music",
    "pause_music",
    "open_app",
    "close_app",
    "web_search",
    "youtube_search",
    "increase_volume",
    "decrease_volume",
    "mute_volume",
    "unmute_volume",
    "set_volume",
    "shutdown_pc",
    "restart_pc",
    "lock_screen",
    "tell_time",
    "tell_date",
    "open_browser",
    "take_screenshot",
    "remember_fact",
    "recall_memory",
    "conversation",
    "weather",
    "set_reminder",
    "file_search",
]
