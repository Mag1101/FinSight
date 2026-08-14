"""
FinSight — Database Service
Handles SQLite storage for documents and their extracted text/chunks.

Uses Python's built-in sqlite3 — zero additional dependencies.
Stores: document metadata, full extracted text, text chunks for Q&A.

Database file: backend/finsight.db (created automatically on first run)
"""

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Database path — stored inside backend directory
# ---------------------------------------------------------------------------
DB_PATH = Path(__file__).parent.parent / "finsight.db"


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Get a SQLite connection with row_factory for dict-like access."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# Schema initialisation — creates tables if they don't exist
# ---------------------------------------------------------------------------
def init_db():
    """
    Create the database tables on first run.
    Called once at application startup.

    Tables:
      documents — one row per uploaded PDF
      chunks    — one row per text chunk (for Q&A retrieval)
    """
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id          TEXT PRIMARY KEY,
                filename    TEXT NOT NULL,
                company_name TEXT,
                page_count  INTEGER,
                full_text   TEXT,
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chunks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                char_start  INTEGER NOT NULL,
                text        TEXT NOT NULL,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            );
        """)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Document operations
# ---------------------------------------------------------------------------
def save_document(
    filename: str,
    full_text: str,
    page_count: int,
    company_name: str,
    chunks: list[dict],
) -> str:
    """
    Save a processed document and its chunks to the database.
    Returns the new document_id (UUID).
    """
    document_id = str(uuid.uuid4())
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO documents (id, filename, company_name, page_count, full_text)
            VALUES (?, ?, ?, ?, ?)
            """,
            (document_id, filename, company_name, page_count, full_text),
        )

        # Insert all chunks in one batch
        conn.executemany(
            """
            INSERT INTO chunks (document_id, chunk_index, char_start, text)
            VALUES (?, ?, ?, ?)
            """,
            [
                (document_id, chunk["chunk_index"], chunk["char_start"], chunk["text"])
                for chunk in chunks
            ],
        )

        conn.commit()
        return document_id
    finally:
        conn.close()


def get_document(document_id: str) -> Optional[sqlite3.Row]:
    """Retrieve document metadata and full text by ID."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
        return row
    finally:
        conn.close()


def get_chunks(document_id: str) -> list[dict]:
    """Retrieve all chunks for a document, ordered by chunk_index."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT chunk_index, char_start, text FROM chunks WHERE document_id = ? ORDER BY chunk_index",
            (document_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def document_exists(document_id: str) -> bool:
    """Check if a document exists in the database."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT 1 FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
        return row is not None
    finally:
        conn.close()
