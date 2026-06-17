"""
NOVA Assistant — Module 7A: Memory Store
=========================================
Persists facts, preferences, and conversation history.

Primary engine  : ChromaDB (vector store — semantic retrieval)
Fallback engine : SQLite   (keyword retrieval)

The store supports:
  - Saving arbitrary facts: "My name is Arjun"
  - Saving user preferences: "My favorite singer is Arijit Singh"
  - Saving conversation turns for context
  - Updating the user's name
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Optional

from config.settings import (
    CHROMA_DB_PATH,
    MEMORY_COLLECTION_NAME,
    MEMORY_ENGINE,
    SQLITE_DB_PATH,
)
from utils.logger import get_logger

logger = get_logger(__name__)

# ── ChromaDB availability flag ────────────────────────────────────────────
try:
    import chromadb  # type: ignore
    from chromadb.config import Settings as ChromaSettings  # type: ignore
    _CHROMA_AVAILABLE = True
    logger.info("ChromaDB available.")
except ImportError:
    _CHROMA_AVAILABLE = False
    logger.warning(
        "ChromaDB not installed — using SQLite memory. "
        "Install with: pip install chromadb"
    )


class MemoryStore:
    """
    Unified memory store for Nova.

    Usage
    -----
    store = MemoryStore()
    store.save("user_name", "Arjun")
    store.save("favorite_singer", "Arijit Singh")
    store.save_conversation("user", "Play some music")
    store.save_conversation("assistant", "Playing music for you.")
    """

    def __init__(self, engine: str = MEMORY_ENGINE) -> None:
        self.engine = engine if (_CHROMA_AVAILABLE or engine == "sqlite") else "sqlite"
        self._chroma_client = None
        self._chroma_collection = None
        self._sqlite_conn: Optional[sqlite3.Connection] = None

        self._initialize()

    # ── Initialization ────────────────────────────────────────────────────

    def _initialize(self) -> None:
        if self.engine == "chromadb" and _CHROMA_AVAILABLE:
            self._init_chroma()
        else:
            self.engine = "sqlite"
            self._init_sqlite()

    def _init_chroma(self) -> None:
        """Initialize ChromaDB persistent client."""
        Path(CHROMA_DB_PATH).mkdir(parents=True, exist_ok=True)
        try:
            self._chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
            self._chroma_collection = self._chroma_client.get_or_create_collection(
                name=MEMORY_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                "ChromaDB initialized at %s (collection: %s).",
                CHROMA_DB_PATH,
                MEMORY_COLLECTION_NAME,
            )
        except Exception as e:
            logger.error("ChromaDB init failed: %s — falling back to SQLite.", e)
            self.engine = "sqlite"
            self._init_sqlite()

    def _init_sqlite(self) -> None:
        """Initialize SQLite database with required tables."""
        Path(SQLITE_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        self._sqlite_conn = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
        cursor = self._sqlite_conn.cursor()

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS memory (
                id          TEXT PRIMARY KEY,
                key         TEXT NOT NULL,
                value       TEXT NOT NULL,
                category    TEXT DEFAULT 'fact',
                timestamp   REAL NOT NULL,
                metadata    TEXT DEFAULT '{}'
            );

            CREATE INDEX IF NOT EXISTS idx_memory_key ON memory(key);
            CREATE INDEX IF NOT EXISTS idx_memory_category ON memory(category);

            CREATE TABLE IF NOT EXISTS conversations (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                timestamp   REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_conv_timestamp ON conversations(timestamp);
        """)
        self._sqlite_conn.commit()
        logger.info("SQLite memory initialized at %s.", SQLITE_DB_PATH)

    # ── Public API ────────────────────────────────────────────────────────

    def save(
        self,
        key: str,
        value: str,
        category: str = "fact",
        metadata: Optional[dict] = None,
    ) -> None:
        """
        Save a key-value fact to memory.

        Args:
            key:      Memory key (e.g., "user_name", "favorite_singer").
            value:    Value to store.
            category: Category tag ("fact", "preference", "profile").
            metadata: Optional extra metadata dict.
        """
        key = key.lower().strip()
        metadata = metadata or {}
        metadata["category"] = category
        metadata["timestamp"] = time.time()

        if self.engine == "chromadb":
            self._chroma_save(key, value, metadata)
        else:
            self._sqlite_save(key, value, category, metadata)

        logger.info("Memory saved: [%s] %s = %s", category, key, value[:60])

    def save_conversation(self, role: str, content: str) -> None:
        """
        Save a conversation turn.

        Args:
            role:    "user" or "assistant".
            content: Message text.
        """
        if self.engine == "chromadb":
            self._chroma_save(
                key=f"conversation_{int(time.time())}",
                value=f"{role}: {content}",
                metadata={"category": "conversation", "role": role, "timestamp": time.time()},
            )
        else:
            self._sqlite_save_conversation(role, content)

    def update_user_name(self, name: str) -> None:
        """Convenience method to update the user's name."""
        self.save("user_name", name, category="profile")

    # ── ChromaDB implementation ───────────────────────────────────────────

    def _chroma_save(self, key: str, value: str, metadata: dict) -> None:
        doc_id = str(uuid.uuid4())
        try:
            # Check if key already exists and delete it (upsert behavior)
            existing = self._chroma_collection.get(where={"key": key})
            if existing and existing["ids"]:
                self._chroma_collection.delete(ids=existing["ids"])

            self._chroma_collection.add(
                documents=[f"{key}: {value}"],
                ids=[doc_id],
                metadatas=[{**metadata, "key": key, "value": value}],
            )
        except Exception as e:
            logger.error("ChromaDB save error: %s", e, exc_info=True)

    # ── SQLite implementation ─────────────────────────────────────────────

    def _sqlite_save(
        self, key: str, value: str, category: str, metadata: dict
    ) -> None:
        try:
            cursor = self._sqlite_conn.cursor()
            # Upsert: delete existing, insert new
            cursor.execute("DELETE FROM memory WHERE key = ?", (key,))
            cursor.execute(
                "INSERT INTO memory (id, key, value, category, timestamp, metadata) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()),
                    key,
                    value,
                    category,
                    time.time(),
                    json.dumps(metadata),
                ),
            )
            self._sqlite_conn.commit()
        except sqlite3.Error as e:
            logger.error("SQLite save error: %s", e, exc_info=True)

    def _sqlite_save_conversation(self, role: str, content: str) -> None:
        try:
            cursor = self._sqlite_conn.cursor()
            cursor.execute(
                "INSERT INTO conversations (role, content, timestamp) VALUES (?, ?, ?)",
                (role, content, time.time()),
            )
            self._sqlite_conn.commit()
        except sqlite3.Error as e:
            logger.error("SQLite conversation save error: %s", e)

    # ── Cleanup ───────────────────────────────────────────────────────────

    def close(self) -> None:
        """Release database connections."""
        if self._sqlite_conn:
            try:
                self._sqlite_conn.close()
            except Exception:
                pass
        logger.debug("MemoryStore closed.")

    def __del__(self) -> None:
        self.close()
