import sqlite3
from pathlib import Path

import pytest

from scripts.backup_sqlite import create_backup, verify_backup
from scripts.restore_sqlite import restore_backup


def make_db(path: Path, value: str):
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE sample (value TEXT)")
        conn.execute("INSERT INTO sample VALUES (?)", (value,))


def read_value(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT value FROM sample").fetchone()[0]


def test_restore_replaces_database_and_creates_verified_safety_backup(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "active.sqlite3"
    make_db(source, "from backup")
    make_db(target, "current data")
    stale_shm = target.with_name(target.name + "-shm")
    stale_shm.write_bytes(b"stale sidecar")
    backup = create_backup(source, tmp_path / "backups")

    safety = restore_backup(backup, target, tmp_path / "safety")

    assert safety is not None
    assert verify_backup(safety)
    assert read_value(safety) == "current data"
    assert read_value(target) == "from backup"
    assert target.stat().st_mode & 0o777 == 0o600
    assert not stale_shm.exists()


def test_restore_to_new_database_does_not_create_safety_backup(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "new-target.sqlite3"
    make_db(source, "restored")
    backup = create_backup(source, tmp_path / "backups")

    assert restore_backup(backup, target) is None
    assert read_value(target) == "restored"


def test_restore_rejects_corrupted_backup_without_changing_target(tmp_path):
    source = tmp_path / "source.sqlite3"
    target = tmp_path / "active.sqlite3"
    make_db(source, "backup data")
    make_db(target, "keep current")
    backup = create_backup(source, tmp_path / "backups")
    backup.write_bytes(backup.read_bytes() + b"tamper")

    with pytest.raises(ValueError, match="SHA-256"):
        restore_backup(backup, target, tmp_path / "safety")

    assert read_value(target) == "keep current"


def test_restore_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "source.sqlite3"
    make_db(source, "same file")
    backup = create_backup(source, tmp_path / "backups")

    with pytest.raises(ValueError, match="different files"):
        restore_backup(backup, backup)


def test_restore_destination_directory_is_rejected(tmp_path):
    source = tmp_path / "source.sqlite3"
    make_db(source, "backup")
    backup = create_backup(source, tmp_path / "backups")
    target_dir = tmp_path / "destination"
    target_dir.mkdir()

    with pytest.raises(ValueError, match="regular file"):
        restore_backup(backup, target_dir)
