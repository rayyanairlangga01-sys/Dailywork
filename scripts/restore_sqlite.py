#!/usr/bin/env python3
"""Restore a checksum-verified SQLite backup while preserving a safety copy."""
from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.backup_sqlite import create_backup, verify_backup


def restore_backup(backup: Path, target: Path, safety_backup_dir: Path | None = None) -> Path | None:
    """Restore a verified backup atomically; return the safety backup if one was made.

    Stop the Dailywork service before calling this function so no process holds
    the destination database open. The destination is replaced only after the
    restored temporary database passes SQLite's integrity check.
    """
    backup = backup.expanduser().resolve()
    target = target.expanduser().resolve()
    if backup == target:
        raise ValueError("Backup and restore destination must be different files.")
    verify_backup(backup)
    target.parent.mkdir(parents=True, exist_ok=True)

    safety_backup = None
    if target.exists():
        if not target.is_file():
            raise ValueError(f"Restore destination is not a regular file: {target}")
        safety_dir = (safety_backup_dir or target.parent / "pre-restore-backups").expanduser().resolve()
        safety_backup = create_backup(target, safety_dir)

    fd, temp_name = tempfile.mkstemp(prefix=".dailywork-restore-", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        with sqlite3.connect(f"file:{backup}?mode=ro", uri=True) as src, sqlite3.connect(temp_path) as dst:
            src.backup(dst)
            integrity = dst.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise RuntimeError(f"Restored database integrity check failed: {integrity}")
        os.chmod(temp_path, 0o600)
        # A stopped SQLite service may leave WAL/SHM/journal sidecars. Remove
        # these only after the restored temporary DB passed integrity checks.
        for suffix in ("-wal", "-shm", "-journal"):
            target.with_name(target.name + suffix).unlink(missing_ok=True)
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)
    return safety_backup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True, type=Path, help="Verified backup file (must have its .sha256 sidecar)")
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", "sqlite:///./data/dailywork.db"))
    parser.add_argument("--safety-backup-dir", type=Path, help="Where to store a backup of the current database before replacement")
    parser.add_argument("--yes", action="store_true", help="Skip the interactive RESTORE confirmation")
    args = parser.parse_args()
    try:
        from scripts.backup_sqlite import sqlite_path_from_url
        target = sqlite_path_from_url(args.database_url)
        if not args.yes:
            print("WARNING: Stop Dailywork first. This will replace the active SQLite database.")
            print(f"Backup: {args.backup.expanduser().resolve()}")
            print(f"Destination: {target}")
            confirmation = input('Type "RESTORE" to continue: ')
            if confirmation != "RESTORE":
                print("Restore cancelled.")
                return 1
        safety = restore_backup(args.backup, target, args.safety_backup_dir)
        print(f"Restore completed and integrity verified: {target}")
        if safety:
            print(f"Pre-restore safety backup created: {safety}")
    except (ValueError, OSError, RuntimeError, sqlite3.DatabaseError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
