# ========================================
# MOORE FAMILY HUB - AUTOMATED BACKUPS
# ========================================

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import uuid
import fcntl

from datetime import datetime
from pathlib import Path
from contextlib import closing


PROJECT = Path(__file__).resolve().parent.parent
BACKUP_ROOT = Path.home() / "moore-family-backups"

RETENTION = 14

PHOTO_DIRECTORIES = (
    "recipe-images",
    "meal-images"
)


def checksum(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def backup_database(destination):

    source = PROJECT / "dashboard.db"

    with closing(sqlite3.connect(
        source.as_uri() + "?mode=ro",
        uri=True,
        timeout=30
    )) as original:

        with closing(sqlite3.connect(
            destination
        )) as snapshot:

            original.backup(snapshot)

            integrity = snapshot.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if integrity != [("ok",)]:
                raise RuntimeError(
                    "Database integrity verification failed"
                )

            violations = snapshot.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError(
                    "Foreign key verification failed"
                )


def create_backup():

    os.umask(0o077)

    BACKUP_ROOT.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700
    )

    BACKUP_ROOT.chmod(0o700)

    with (BACKUP_ROOT / ".backup.lock").open("a") as lock:

        fcntl.flock(lock, fcntl.LOCK_EX)

        create_snapshot()


def create_snapshot():

    timestamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )

    backup_name = (
        f"backup-{timestamp}-{uuid.uuid4().hex[:8]}"
    )

    destination = BACKUP_ROOT / backup_name

    temporary = Path(tempfile.mkdtemp(
        prefix=".pending-",
        dir=BACKUP_ROOT
    ))

    try:

        backup_database(
            temporary / "dashboard.db"
        )

        print("Database snapshot verified.")

        for directory in PHOTO_DIRECTORIES:

            source = PROJECT / "static" / directory

            if source.exists():

                shutil.copytree(
                    source,
                    temporary / directory
                )

                print(f"Copied {directory}")

        files = {}

        for path in sorted(temporary.rglob("*")):

            if path.is_file():

                files[str(path.relative_to(temporary))] = {
                    "bytes": path.stat().st_size,
                    "sha256": checksum(path)
                }

        manifest = {
            "created_at": datetime.now().astimezone().isoformat(),
            "database_integrity": "ok",
            "files": files
        }

        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2)
        )

        temporary.rename(destination)

        print(f"Backup completed: {destination}")
        print(f"Files protected: {len(files)}")

    finally:

        if temporary.exists():
            shutil.rmtree(temporary)

    backups = sorted(
        (
            path for path in BACKUP_ROOT.glob("backup-*")
            if path.is_dir()
            and not path.is_symlink()
            and (path / "manifest.json").is_file()
        ),
        key=lambda path: path.name,
        reverse=True
    )

    for expired in backups[RETENTION:]:

        shutil.rmtree(expired)

        print(f"Expired backup removed: {expired.name}")


if __name__ == "__main__":
    create_backup()
