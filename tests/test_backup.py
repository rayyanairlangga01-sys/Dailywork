import sqlite3
from pathlib import Path
import pytest
from scripts.backup_sqlite import create_backup, prune_backups, sqlite_path_from_url, verify_backup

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

def test_backup_checksum_matches_and_same_second_backups_do_not_overwrite(tmp_path):
    import hashlib
    source = tmp_path / "database.sqlite"
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE data (value INTEGER)")
        conn.execute("INSERT INTO data VALUES (42)")
    backup_one = create_backup(source, tmp_path / "backups")
    backup_two = create_backup(source, tmp_path / "backups")
    assert backup_one != backup_two
    sidecar = backup_one.with_suffix(backup_one.suffix + ".sha256")
    expected = hashlib.sha256(backup_one.read_bytes()).hexdigest()
    assert sidecar.read_text(encoding="utf-8") == f"{expected}  {backup_one.name}\n"
    with sqlite3.connect(backup_two) as conn:
        assert conn.execute("SELECT value FROM data").fetchone() == (42,)


def test_backup_verification_checks_checksum_and_database(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE sample (value TEXT)")
        conn.execute("INSERT INTO sample VALUES ('verified')")
    backup = create_backup(source, tmp_path / "backups")
    assert verify_backup(backup) is True

    backup.write_bytes(backup.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        verify_backup(backup)


def test_backup_verification_rejects_missing_checksum(tmp_path):
    backup = tmp_path / "backup.sqlite3"
    with sqlite3.connect(backup) as conn:
        conn.execute("CREATE TABLE sample (value INTEGER)")
    with pytest.raises(FileNotFoundError, match="checksum"):
        verify_backup(backup)


def test_backup_verification_rejects_checksum_for_another_filename(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as conn:
        conn.execute("CREATE TABLE sample (value INTEGER)")
    backup = create_backup(source, tmp_path / "backups")
    sidecar = backup.with_suffix(backup.suffix + ".sha256")
    sidecar.write_text(sidecar.read_text(encoding="utf-8").replace(backup.name, "other.sqlite3"), encoding="utf-8")
    with pytest.raises(ValueError, match="filename"):
        verify_backup(backup)
