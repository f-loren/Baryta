"""Remembers each file's fingerprints by path, size and mtime, so a roll opened again skips the
seeks that ``file_hashes`` costs on a spinning disk. Off until ``enable`` names a database."""

import os
import sqlite3
import threading
import time
from typing import Optional

# A file changed twice within the filesystem's mtime granularity can keep its size and mtime,
# so a fingerprint taken this soon after a write is not stored.
_SETTLE_SECONDS = 2.0

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None


def enable(db_path: str) -> None:
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        conn = sqlite3.connect(db_path, check_same_thread=False)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS hashes (path TEXT PRIMARY KEY, size INTEGER, mtime_ns INTEGER, hash BLOB, legacy BLOB) WITHOUT ROWID"
        )
        conn.commit()
        _conn = conn


def disable() -> None:
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None


def _key(file_path: str) -> tuple[str, os.stat_result]:
    return os.path.normcase(os.path.abspath(file_path)), os.stat(file_path)


def get(file_path: str) -> Optional[tuple[str, str]]:
    if _conn is None:
        return None
    try:
        path, st = _key(file_path)
        with _lock:
            if _conn is None:
                return None
            row = _conn.execute("SELECT size, mtime_ns, hash, legacy FROM hashes WHERE path = ?", (path,)).fetchone()
    except (OSError, sqlite3.Error):
        return None
    if row is None or row[0] != st.st_size or row[1] != st.st_mtime_ns:
        return None
    current = row[2].hex()
    return current, row[3].hex() if row[3] is not None else current


def put(file_path: str, current: str, legacy: str) -> None:
    if _conn is None:
        return
    try:
        path, st = _key(file_path)
        if time.time() - st.st_mtime_ns / 1e9 < _SETTLE_SECONDS:
            return
        row = (path, st.st_size, st.st_mtime_ns, bytes.fromhex(current), None if legacy == current else bytes.fromhex(legacy))
        with _lock:
            if _conn is None:
                return
            _conn.execute("INSERT OR REPLACE INTO hashes VALUES (?, ?, ?, ?, ?)", row)
            _conn.commit()
    except (OSError, ValueError, sqlite3.Error):
        pass
