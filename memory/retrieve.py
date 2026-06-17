"""
NOVA Assistant — Module 7B: Memory Retrieval
=============================================
Retrieves facts, preferences, and relevant conversation history
from the persistent memory store.

Supports:
  - Exact key lookup (get user_name)
  - Semantic similarity search (ChromaDB)
  - Keyword search (SQLite LIKE)
  - Recent conversation history retrieval
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from config.settings import (
    CHROMA_DB_PATH,
    CONVERSATION_HISTORY_LIMIT,
    MAX_MEMORY_RESULTS,
    MEMORY_COLLECTION_NAME,
    MEMORY_ENGINE,
    SQLITE_DB_PATH,
)
from utils.logger import get_logger

logger = get_logger(__name__)

try:
    import chromadb  # type: ignore
    _CHROMA_AVAILABLE = True
except ImportError:
    _CHROMA_AVAILABLE = False


class MemoryRetriever:
    """
    Retrieves memories from ChromaDB or SQLite.

    Usage
    -----
    retriever = MemoryRetriever()
    name = retriever.get("user_name")
    singer = retriever.get("favorite_singer")
    context = retriever.search("music preference")
    history = retriever.get_recent_conversations(5)
    """

    def __init__(self, engine: str = MEMORY_ENGINE) -> None:
        self.engine = engine if (_CHROMA_AVAILABLE or engine == "sqlite") else "sqlite"
        self._chroma_client = None
        self._chroma_collection = None
        self._sqlite_conn: Optional[sqlite3.Connection] = None

        self._connect()

    # ── Connection ────────────────────────────────────────────────────────

    def _connect(self) -> None:
        if self.engine == "chromadb" and _CHROMA_AVAILABLE:
            try:
                self._chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
                self._chroma_collection = self._chroma_client.get_or_create_collection(
                    name=MEMORY_COLLECTION_NAME
                )
                logger.debug("MemoryRetriever connected to ChromaDB.")
            except Exception as e:
                logger.warning("ChromaDB retriever init failed: %s — using SQLite.", e)
                self.engine = "sqlite"

        if self.engine == "sqlite":
            try:
                self._sqlite_conn = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
                logger.debug("MemoryRetriever connected to SQLite.")
            except sqlite3.Error as e:
                logger.error("SQLite connection failed: %s", e)

    # ── Public API ────────────────────────────────────────────────────────

    def get(self, key: str) -> Optional[str]:
        """
        Retrieve a specific memory by exact key.

        Args:
            key: Memory key (e.g., "user_name", "favorite_singer").

        Returns:
            The stored value string, or None if not found.
        """
        key = key.lower().strip()

        if self.engine == "chromadb":
            return self._chroma_get_exact(key)
        else:
            return self._sqlite_get_exact(key)

    def search(self, query: str, n_results: int = MAX_MEMORY_RESULTS) -> list[dict]:
        """
        Semantic / keyword search for relevant memories.

        Args:
            query:     Natural language query to search against stored memories.
            n_results: Maximum number of results to return.

        Returns:
            List of dicts with keys: key, value, category, timestamp.
        """
        if not query.strip():
            return []

        if self.engine == "chromadb":
            return self._chroma_search(query, n_results)
        else:
            return self._sqlite_search(query, n_results)

    def get_context_for_prompt(self, query: str) -> str:
        """
        Build a context string for the LLM from relevant memories.

        Args:
            query: Current user query to find relevant context for.

        Returns:
            A formatted string of relevant memories, or empty string.
        """
        memories = self.search(query, n_results=MAX_MEMORY_RESULTS)
        if not memories:
            return ""

        lines = []
        for mem in memories:
            key = mem.get("key", "")
            value = mem.get("value", "")
            if key and value:
                lines.append(f"- {key.replace('_', ' ').title()}: {value}")

        if lines:
            context = "Known facts about the user:\n" + "\n".join(lines)
            logger.debug("Memory context built: %d items.", len(lines))
            return context

        return ""

    def get_recent_conversations(
        self, limit: int = CONVERSATION_HISTORY_LIMIT
    ) -> list[dict]:
        """
        Retrieve the most recent conversation turns.

        Args:
            limit: Maximum number of conversation turns to return.

        Returns:
            List of {"role": str, "content": str} dicts.
        """
        if self.engine == "sqlite" and self._sqlite_conn:
            return self._sqlite_recent_conversations(limit)
        elif self.engine == "chromadb":
            return self._chroma_recent_conversations(limit)
        return []

    def get_user_name(self) -> Optional[str]:
        """Convenience: retrieve the user's stored name."""
        return self.get("user_name")

    def get_all_facts(self) -> list[dict]:
        """Return all stored facts."""
        if self.engine == "sqlite" and self._sqlite_conn:
            try:
                cursor = self._sqlite_conn.cursor()
                rows = cursor.execute(
                    "SELECT key, value, category, timestamp FROM memory ORDER BY timestamp DESC"
                ).fetchall()
                return [
                    {"key": r[0], "value": r[1], "category": r[2], "timestamp": r[3]}
                    for r in rows
                ]
            except sqlite3.Error as e:
                logger.error("get_all_facts error: %s", e)
        return []

    # ── ChromaDB implementations ──────────────────────────────────────────

    def _chroma_get_exact(self, key: str) -> Optional[str]:
        try:
            results = self._chroma_collection.get(where={"key": key})
            if results and results["metadatas"]:
                return results["metadatas"][0].get("value")
        except Exception as e:
            logger.error("ChromaDB get error: %s", e)
        return None

    def _chroma_search(self, query: str, n_results: int) -> list[dict]:
        try:
            results = self._chroma_collection.query(
                query_texts=[query],
                n_results=min(n_results, self._chroma_collection.count() or 1),
            )
            memories = []
            if results and results["metadatas"]:
                for meta in results["metadatas"][0]:
                    memories.append({
                        "key":       meta.get("key", ""),
                        "value":     meta.get("value", ""),
                        "category":  meta.get("category", "fact"),
                        "timestamp": meta.get("timestamp", 0),
                    })
            return memories
        except Exception as e:
            logger.error("ChromaDB search error: %s", e)
            return []

    def _chroma_recent_conversations(self, limit: int) -> list[dict]:
        try:
            results = self._chroma_collection.get(
                where={"category": "conversation"},
            )
            if results and results["metadatas"]:
                # Sort by timestamp descending and take last `limit`
                combined = sorted(
                    results["metadatas"],
                    key=lambda x: x.get("timestamp", 0),
                    reverse=True,
                )[:limit]
                # Reverse to chronological order
                combined = list(reversed(combined))
                turns = []
                for meta in combined:
                    doc = meta.get("value", "")
                    if ": " in doc:
                        role, content = doc.split(": ", 1)
                        turns.append({"role": role.strip(), "content": content.strip()})
                return turns
        except Exception as e:
            logger.error("ChromaDB conversation retrieval error: %s", e)
        return []

    # ── SQLite implementations ────────────────────────────────────────────

    def _sqlite_get_exact(self, key: str) -> Optional[str]:
        try:
            cursor = self._sqlite_conn.cursor()
            row = cursor.execute(
                "SELECT value FROM memory WHERE key = ? ORDER BY timestamp DESC LIMIT 1",
                (key,),
            ).fetchone()
            if row:
                return row[0]
        except sqlite3.Error as e:
            logger.error("SQLite get error: %s", e)
        return None

    def _sqlite_search(self, query: str, n_results: int) -> list[dict]:
        try:
            cursor = self._sqlite_conn.cursor()
            # Simple keyword search across key and value columns
            search_term = f"%{query.lower()}%"
            rows = cursor.execute(
                """
                SELECT key, value, category, timestamp
                FROM memory
                WHERE LOWER(key) LIKE ? OR LOWER(value) LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (search_term, search_term, n_results),
            ).fetchall()
            return [
                {"key": r[0], "value": r[1], "category": r[2], "timestamp": r[3]}
                for r in rows
            ]
        except sqlite3.Error as e:
            logger.error("SQLite search error: %s", e)
            return []

    def _sqlite_recent_conversations(self, limit: int) -> list[dict]:
        try:
            cursor = self._sqlite_conn.cursor()
            rows = cursor.execute(
                """
                SELECT role, content FROM conversations
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            # Return in chronological order
            return [{"role": r[0], "content": r[1]} for r in reversed(rows)]
        except sqlite3.Error as e:
            logger.error("SQLite conversation retrieval error: %s", e)
            return []

    # ── Cleanup ───────────────────────────────────────────────────────────

    def close(self) -> None:
        if self._sqlite_conn:
            try:
                self._sqlite_conn.close()
            except Exception:
                pass

    def __del__(self) -> None:
        self.close()
