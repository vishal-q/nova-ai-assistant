"""
NOVA Assistant — Module 5: Intent Classification Engine
=========================================================
Routes user natural-language input to a structured intent + parameters.

Strategy (fastest-first waterfall):
1. Rule-based keyword matcher   — instant, zero compute
2. Local LLM structured prompt  — fallback for ambiguous input

Output format (always a dict):
{
    "intent": "<intent_name>",
    "app":    "<app_name>",          # open_app / close_app
    "query":  "<search_query>",      # web_search / youtube_search
    "song":   "<song_name>",         # play_music
    "fact":   "<fact_to_remember>",  # remember_fact
    "key":    "<memory_key>",        # recall_memory
    "raw":    "<original_text>"      # always present
}
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Optional

from config.settings import SUPPORTED_INTENTS
from utils.logger import get_logger

if TYPE_CHECKING:
    from brain.llm import LLMEngine

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Keyword rule tables
# Each entry: (regex_pattern, intent, extra_fields_extractor_or_None)
# ─────────────────────────────────────────────────────────────────────────────

_APP_NAMES = [
    "chrome", "firefox", "browser", "spotify", "vlc", "notepad", "calculator",
    "vscode", "vs code", "visual studio", "word", "excel", "powerpoint",
    "paint", "cmd", "command prompt", "powershell", "task manager",
    "file explorer", "explorer", "settings",
]

# Pre-compiled intent rule patterns: (compiled_re, intent, group_name_or_None)
_RULES: list[tuple[re.Pattern, str, Optional[str]]] = []


def _r(pattern: str, intent: str, group: Optional[str] = None) -> None:
    """Register a rule."""
    _RULES.append((re.compile(pattern, re.IGNORECASE), intent, group))


# Time / Date
_r(r"\b(time|samay|baj|kitne baj|what time)\b", "tell_time")
_r(r"\b(date|aaj ka date|today.?s date|what.?s today)\b", "tell_date")

# Volume
_r(r"\b(volume up|increase volume|louder|awaaz badha|thoda louder)\b", "increase_volume")
_r(r"\b(volume down|decrease volume|quieter|awaaz kam|awaaz ghata)\b", "decrease_volume")
_r(r"\b(mute|chup|awaaz band)\b", "mute_volume")
_r(r"\b(unmute|awaaz chalu|sound on)\b", "unmute_volume")
_r(r"\bset volume\s+(?:to\s+)?(\d+)\b", "set_volume", "level")

# Music
_r(r"\b(play|chala|bajao|gaana chala|music chala)\b.*\b(music|song|gaana|gana)\b", "play_music")
_r(r"\bplay\b\s+(.+)", "play_music", "song")
_r(r"\b(stop music|music stop|band kar|pause music|music pause)\b", "stop_music")
_r(r"\b(pause|ruk|rok)\b", "pause_music")

# System
_r(r"\b(shutdown|shut down|band kar do|pc band|computer band)\b", "shutdown_pc")
_r(r"\b(restart|reboot|dobara chalu)\b", "restart_pc")
_r(r"\b(lock|screen lock|lock screen|pc lock)\b", "lock_screen")
_r(r"\b(screenshot|screen capture|screen shot)\b", "take_screenshot")

# Browser
_r(r"\b(open browser|browser open|internet open|chrome open|firefox open)\b", "open_browser")
_r(r"\b(youtube|yt)\b.*\b(search|play|dhundh|dekhao)\b", "youtube_search")
_r(r"\b(search|dhundh|find)\b\s+\b(youtube|yt)\b\s+(.+)", "youtube_search", "query")
_r(r"\b(search|dhundh|find)\b\s+(.+)\b(on youtube|on yt)\b", "youtube_search", "query")
_r(r"\b(search|dhundh|google|find)\b\s+(.+)", "web_search", "query")

# Memory
_r(r"\b(remember|yaad rakh|store|note)\b\s+(.+)", "remember_fact", "fact")
_r(r"\b(recall|remind me|what did i say about|yaad karo)\b\s*(.+)?", "recall_memory", "key")

# Open / Close app
_r(
    r"\b(open|start|launch|chalu|kholo|chalaao)\b\s+("
    + "|".join(re.escape(a) for a in _APP_NAMES)
    + r")",
    "open_app",
    "app",
)
_r(
    r"\b(close|stop|band|exit|quit)\b\s+("
    + "|".join(re.escape(a) for a in _APP_NAMES)
    + r")",
    "close_app",
    "app",
)

# Generic open app (any word after open/launch)
_r(r"\b(open|launch|start|chalu|kholo)\b\s+(\w[\w\s]*)", "open_app", "app")
_r(r"\b(close|exit|quit|band karo)\b\s+(\w[\w\s]*)", "close_app", "app")

# Weather
_r(r"\b(weather|mausam|temperature|garmi|sardi)\b", "weather")

# Conversation fallback
_r(r".*", "conversation")


# ─────────────────────────────────────────────────────────────────────────────
# LLM prompt template for structured intent extraction
# ─────────────────────────────────────────────────────────────────────────────

_LLM_INTENT_PROMPT = """You are an intent classifier for an AI voice assistant.
Classify the following user command into a JSON object.

Supported intents: {intents}

Rules:
- Return ONLY valid JSON, no explanation.
- Include "intent" field always.
- Include "app" field if intent is open_app or close_app.
- Include "query" field if intent is web_search or youtube_search.
- Include "song" field if intent is play_music.
- Include "fact" field if intent is remember_fact.
- Include "key" field if intent is recall_memory.
- "raw" field must always contain the original command.

User command: "{command}"

JSON response:"""


class IntentRouter:
    """
    Classifies natural language commands into structured intents.

    Usage
    -----
    router = IntentRouter(llm_engine)
    result = router.classify("Open Chrome browser")
    # → {"intent": "open_app", "app": "chrome", "raw": "Open Chrome browser"}
    """

    def __init__(self, llm: Optional["LLMEngine"] = None) -> None:
        self._llm = llm

    # ── Public API ────────────────────────────────────────────────────────

    def classify(self, text: str) -> dict:
        """
        Classify user text into an intent dict.

        First tries keyword rules (instant), then falls back to LLM.
        """
        text = text.strip()
        if not text:
            return {"intent": "conversation", "raw": text}

        # Step 1: Rule-based classification
        result = self._rule_based(text)
        if result and result.get("intent") != "conversation":
            logger.info("Rule-based intent: %s", result)
            return result

        # Step 2: LLM-based classification (if LLM available)
        if self._llm:
            llm_result = self._llm_classify(text)
            if llm_result:
                logger.info("LLM-based intent: %s", llm_result)
                return llm_result

        # Step 3: Default to conversation
        logger.info("Defaulting to conversation intent for: '%s'", text)
        return {"intent": "conversation", "raw": text}

    # ── Rule-based engine ─────────────────────────────────────────────────

    def _rule_based(self, text: str) -> Optional[dict]:
        """Try every rule pattern and return the first match."""
        for pattern, intent, group_name in _RULES:
            match = pattern.search(text)
            if match:
                result: dict = {"intent": intent, "raw": text}

                if group_name and match.lastindex:
                    # Extract the captured group
                    try:
                        captured = match.group(match.lastindex).strip()
                        result[group_name] = captured
                    except IndexError:
                        pass

                return self._normalize(result)

        return None

    # ── LLM-based engine ──────────────────────────────────────────────────

    def _llm_classify(self, text: str) -> Optional[dict]:
        """Use the LLM to classify ambiguous commands into JSON."""
        prompt = _LLM_INTENT_PROMPT.format(
            intents=", ".join(SUPPORTED_INTENTS),
            command=text,
        )

        try:
            raw_response = self._llm.generate(prompt)
            logger.debug("LLM intent raw response: %s", raw_response)

            # Extract JSON from the response
            json_str = self._extract_json(raw_response)
            if not json_str:
                return None

            data = json.loads(json_str)

            # Validate intent
            if data.get("intent") not in SUPPORTED_INTENTS:
                data["intent"] = "conversation"

            data.setdefault("raw", text)
            return self._normalize(data)

        except json.JSONDecodeError as e:
            logger.warning("LLM returned invalid JSON: %s | raw: %s", e, raw_response[:200])
            return None
        except Exception as e:
            logger.error("LLM intent classification error: %s", e, exc_info=True)
            return None

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _extract_json(text: str) -> Optional[str]:
        """Extract the first JSON object from a potentially noisy string."""
        # Try to find {...} block
        match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
        if match:
            return match.group(0)
        return None

    @staticmethod
    def _normalize(result: dict) -> dict:
        """Normalize field values to lowercase strings where applicable."""
        for key in ("intent", "app", "query", "song"):
            if key in result and isinstance(result[key], str):
                result[key] = result[key].lower().strip()
        return result
