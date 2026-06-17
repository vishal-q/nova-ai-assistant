"""
NOVA Assistant — Module 4: Local LLM Engine
============================================
Connects to a locally running Ollama server and sends/receives
messages using the chat completion API.

Model: llama3 (default) — or any model pulled in Ollama.
Endpoint: http://localhost:11434

Ollama must be running before starting NOVA:
    ollama serve
    ollama pull llama3
"""

from __future__ import annotations

import json
import time
from typing import Generator, Optional

import requests

from config.settings import (
    ASSISTANT_NAME,
    LLM_CONTEXT_WINDOW,
    LLM_MAX_TOKENS,
    LLM_TEMPERATURE,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
    SYSTEM_PROMPT,
)
from utils.logger import get_logger

logger = get_logger(__name__)

# Ollama API endpoints
_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"
_GENERATE_ENDPOINT = f"{OLLAMA_BASE_URL}/api/generate"
_TAGS_ENDPOINT = f"{OLLAMA_BASE_URL}/api/tags"


class LLMEngine:
    """
    Wraps the Ollama local inference server.

    Supports:
    - Single-turn generation
    - Multi-turn chat with history
    - Streaming responses
    - Health checking

    Usage
    -----
    llm = LLMEngine()
    response = llm.chat("What is the capital of India?")
    print(response)
    """

    def __init__(
        self,
        model: str = OLLAMA_MODEL,
        system_prompt: str = SYSTEM_PROMPT,
        temperature: float = LLM_TEMPERATURE,
        max_tokens: int = LLM_MAX_TOKENS,
    ) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._conversation_history: list[dict] = []

        # Verify Ollama is reachable at startup
        self._check_ollama_health()

    # ── Public API ────────────────────────────────────────────────────────

    def chat(
        self,
        user_message: str,
        context: Optional[str] = None,
        include_history: bool = True,
    ) -> str:
        """
        Send a message and get a text response.

        Args:
            user_message:    The user's input text.
            context:         Optional extra context injected into the system prompt.
            include_history: Whether to include conversation history in the request.

        Returns:
            The assistant's response as a string.
        """
        if not user_message.strip():
            return "I didn't catch that. Could you please repeat?"

        messages = self._build_messages(user_message, context, include_history)

        logger.debug("Sending to LLM (%s): '%s'", self.model, user_message[:80])
        start = time.time()

        try:
            response_text = self._call_ollama_chat(messages)
            elapsed = time.time() - start
            logger.info(
                "LLM response received in %.2fs: '%s'",
                elapsed,
                response_text[:80],
            )

            # Ensure boss is addressed
            response_text = self._ensure_boss(response_text)

            # Update conversation history
            if include_history:
                self._conversation_history.append(
                    {"role": "user", "content": user_message}
                )
                self._conversation_history.append(
                    {"role": "assistant", "content": response_text}
                )
                # Keep history within context window limits
                self._trim_history()

            return response_text

        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to Ollama at %s", OLLAMA_BASE_URL)
            return (
                "I can't connect to my brain right now boss. "
                "Please make sure Ollama is running."
            )
        except requests.exceptions.Timeout:
            logger.error("Ollama request timed out after %ds — retrying once", OLLAMA_TIMEOUT)
            # Retry once with shorter prompt
            try:
                short_messages = [
                    {"role": "system", "content": "Reply in 1 sentence only. Address user as boss."},
                    {"role": "user",   "content": user_message},
                ]
                response_text = self._call_ollama_chat(short_messages)
                if response_text:
                    return self._ensure_boss(response_text)
            except Exception:
                pass
            return "Sorry boss, I'm thinking slowly right now. Please try again."
        except Exception as e:
            logger.error("LLM error: %s", e, exc_info=True)
            return "Sorry boss, I hit an error. Please try again."

    @staticmethod
    def _ensure_boss(text: str) -> str:
        """Make sure response addresses user as 'boss' if not already."""
        if not text:
            return text
        if "boss" not in text.lower():
            # Add boss at a natural point
            if text.endswith("?"):
                text = text[:-1] + ", boss?"
            elif text.endswith("."):
                text = text[:-1] + ", boss."
            elif text.endswith("!"):
                text = text[:-1] + ", boss!"
            else:
                text = text + ", boss."
        return text

    def generate(self, prompt: str) -> str:
        """
        Single-shot text generation (no history).

        Useful for structured tasks like JSON intent extraction.
        """
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
            }
            resp = requests.post(
                _GENERATE_ENDPOINT,
                json=payload,
                timeout=OLLAMA_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "").strip()

        except requests.exceptions.ConnectionError:
            logger.error("Ollama not reachable for generate call.")
            return ""
        except Exception as e:
            logger.error("Generate error: %s", e, exc_info=True)
            return ""

    def clear_history(self) -> None:
        """Reset the conversation history."""
        self._conversation_history.clear()
        logger.debug("Conversation history cleared.")

    def set_system_prompt(self, prompt: str) -> None:
        """Replace the system prompt."""
        self.system_prompt = prompt

    @property
    def history(self) -> list[dict]:
        return list(self._conversation_history)

    # ── Ollama API calls ──────────────────────────────────────────────────

    def _call_ollama_chat(self, messages: list[dict]) -> str:
        """POST to Ollama /api/chat and return the response content."""
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "num_ctx": LLM_CONTEXT_WINDOW,
            },
        }

        resp = requests.post(
            _CHAT_ENDPOINT,
            json=payload,
            timeout=OLLAMA_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        # Handle Ollama chat response format
        message = data.get("message", {})
        content = message.get("content", "")

        if not content:
            # Fallback: some Ollama versions return response at top level
            content = data.get("response", "")

        return content.strip()

    # ── Message construction ──────────────────────────────────────────────

    def _build_messages(
        self,
        user_message: str,
        context: Optional[str],
        include_history: bool,
    ) -> list[dict]:
        """Assemble the messages list for the chat API."""
        system_content = self.system_prompt
        if context:
            system_content += f"\n\nAdditional context:\n{context}"

        messages: list[dict] = [{"role": "system", "content": system_content}]

        if include_history:
            messages.extend(self._conversation_history)

        messages.append({"role": "user", "content": user_message})
        return messages

    def _trim_history(self) -> None:
        """Keep conversation history within sensible limits (last N turns)."""
        from config.settings import CONVERSATION_HISTORY_LIMIT

        max_messages = CONVERSATION_HISTORY_LIMIT * 2  # user + assistant per turn
        if len(self._conversation_history) > max_messages:
            self._conversation_history = self._conversation_history[-max_messages:]
            logger.debug("History trimmed to %d messages.", max_messages)

    # ── Health check ──────────────────────────────────────────────────────

    def _check_ollama_health(self) -> None:
        """Check that Ollama is running and the required model is available."""
        try:
            resp = requests.get(_TAGS_ENDPOINT, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            available_models = [m["name"] for m in data.get("models", [])]
            base_names = [m.split(":")[0] for m in available_models]

            if self.model not in available_models and self.model not in base_names:
                logger.warning(
                    "Model '%s' not found in Ollama. Available: %s. "
                    "Pull it with: ollama pull %s",
                    self.model,
                    available_models,
                    self.model,
                )
            else:
                logger.info(
                    "Ollama healthy. Model '%s' is available.", self.model
                )
        except requests.exceptions.ConnectionError:
            logger.warning(
                "⚠  Ollama is not running! Start it with: ollama serve\n"
                "   Then pull a model: ollama pull %s",
                self.model,
            )
        except Exception as e:
            logger.warning("Ollama health check failed: %s", e)
