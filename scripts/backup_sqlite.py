#!/usr/bin/env python3
"""Create a verified SQLite backup using SQLite's online backup API."""
from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote


def sqlite_path_from_url(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise ValueError("This tool supports SQLite URLs only. For PostgreSQL use pg_dump.")
    raw = url[len("sqlite:///"):]
    if raw.startswith("/"):
        path = Path(raw)
    else:
        path = Path(raw)
    if str(path) == ":memory:":
        raise ValueError("Cannot back up an in-memory SQLite database.")
    return Path(unquote(str(path))).expanduser().resolve()


def create_backup(source: Path, destination_dir: Path) -> Path:
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(f"SQLite database not found: {source}")
    destination_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = destination_dir / f"dailywork-{timestamp}.sqlite3"
    fd, temp_name = tempfile.mkstemp(prefix=".dailywork-backup-", suffix=".tmp", dir=destination_dir)
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src, sqlite3.connect(temp_path) as dst:
            src.backup(dst)
            result = dst.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise RuntimeError(f"Backup integrity check failed: {result}")
        os.chmod(temp_path, 0o600)
        temp_path.replace(target)
        hasher = hashlib.sha256()
        with target.open("rb") as backup_file:
            for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        target.with_suffix(target.suffix + ".sha256").write_text(f"{digest}  {target.name}\\n", encoding="utf-8")
        os.chmod(target.with_suffix(target.suffix + ".sha256"), 0o600)
        return target
    finally:
        if temp_path.exists():
            temp_path.unlink()


def prune_backups(directory: Path, retention_days: int) -> int:
    if retention_days < 1:
        raise ValueError("Retention must be at least one day.")
    cutoff = datetime.now(timezone.utc).timestamp() - retention_days * 86400
    removed = 0
    for file in directory.glob("dailywork-*.sqlite3"):
        if file.stat().st_mtime < cutoff:
            file.unlink(missing_ok=True)
            file.with_suffix(file.suffix + ".sha256").unlink(missing_ok=True)
            removed += 1
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", "sqlite:///./data/dailywork.db"))
    parser.add_argument("--destination", default=os.environ.get("DAILYWORK_BACKUP_DIR", "./backups"))
    parser.add_argument("--retention-days", type=int, default=int(os.environ.get("DAILYWORK_BACKUP_RETENTION_DAYS", "30")))
    args = parser.parse_args()
    try:
        source = sqlite_path_from_url(args.database_url)
        destination = Path(args.destination).expanduser().resolve()
        backup = create_backup(source, destination)
        removed = prune_backups(destination, args.retention_days)
        print(f"Verified backup created: {backup}")
        print(f"Old backups removed: {removed}")
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
