import sqlite3
from pathlib import Path
import pytest
from scripts.backup_sqlite import create_backup, prune_backups, sqlite_path_from_url

def test_backup_creates_verified_copy(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE sample (value TEXT)")
        conn.execute("INSERT INTO sample VALUES ('keep me')")
    backup = create_backup(source, tmp_path / "backups")
    assert backup.exists()
    assert backup.stat().st_mode & 0o777 == 0o600
    assert backup.with_suffix(backup.suffix + ".sha256").exists()
    with sqlite3.connect(backup) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("SELECT value FROM sample").fetchone()[0] == "keep me"

def test_backup_missing_source_fails(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_backup(tmp_path / "missing.db", tmp_path / "backups")

def test_database_url_rejects_postgres():
    with pytest.raises(ValueError, match="SQLite"):
        sqlite_path_from_url("postgresql://host/db")

def test_prune_removes_old_backup_and_sidecar(tmp_path):
    old = tmp_path / "dailywork-old.sqlite3"
    old.write_bytes(b"")
    sidecar = old.with_suffix(old.suffix + ".sha256")
    sidecar.write_text("checksum")
    import os, time
    os.utime(old, (time.time() - 40 * 86400, time.time() - 40 * 86400))
    assert prune_backups(tmp_path, 30) == 1
    assert not old.exists()
    assert not sidecar.exists()
