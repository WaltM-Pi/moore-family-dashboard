# ========================================
# MOORE FAMILY HUB - BACKUP VERIFICATION
# ========================================

import hashlib
import json
import shutil
import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing


BACKUP_ROOT = Path.home() / "moore-family-backups"


def checksum(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def verify_backup():

    backups = sorted(
        path for path in BACKUP_ROOT.glob("backup-*")
        if path.is_dir()
        and not path.is_symlink()
        and (path / "manifest.json").is_file()
    )

    if not backups:
        raise RuntimeError("No completed backups found")

    latest = backups[-1]

    print(f"Verifying backup: {latest.name}")

    manifest = json.loads(
        (latest / "manifest.json").read_text()
    )

    files = manifest["files"]

    for name, expected in files.items():

        path = (latest / name).resolve()

        if not path.is_relative_to(latest.resolve()):
            raise RuntimeError("Unsafe backup file path")

        if not path.is_file():
            raise RuntimeError(f"Missing file: {name}")

        if path.stat().st_size != expected["bytes"]:
            raise RuntimeError(f"Size mismatch: {name}")

        if checksum(path) != expected["sha256"]:
            raise RuntimeError(f"Checksum mismatch: {name}")

    print(f"PASS: All {len(files)} file checksums verified")

    with tempfile.TemporaryDirectory(
        prefix="moore-restore-test-"
    ) as directory:

        restored = Path(directory) / "restored"

        shutil.copytree(latest, restored)

        print("PASS: Backup restored to isolated directory")

        for name, expected in files.items():

            if checksum(restored / name) != expected["sha256"]:
                raise RuntimeError("Restored file mismatch")

        print("PASS: Restored file checksums verified")

        database = restored / "dashboard.db"

        with closing(sqlite3.connect(
            database.as_uri() + "?mode=ro",
            uri=True
        )) as conn:

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if integrity != [("ok",)]:
                raise RuntimeError("Restored database corrupted")

            print("PASS: Restored database integrity")

            violations = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError("Foreign key violations")

            print("PASS: Restored foreign key integrity")

            tables = [
                "meals",
                "meal_ingredients",
                "recipes",
                "recipe_ingredients",
                "grocery_contributions",
                "grocery_purchase_ledger",
                "list_items"
            ]

            print()
            print("=== RESTORED DATABASE RECORDS ===")

            for table in tables:

                count = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                print(f"{table:30} {count}")

            photos = conn.execute("""
                SELECT photo_path
                FROM recipes
                WHERE photo_path IS NOT NULL
                AND photo_path != ''
            """).fetchall()

            for (photo,) in photos:

                if not photo.startswith("/static/recipe-images/"):
                    raise RuntimeError("Unexpected photo path")

                relative = Path(photo.removeprefix("/static/"))

                path = (restored / relative).resolve()

                if not path.is_relative_to(restored.resolve()):
                    raise RuntimeError("Unsafe photo path")

                if not path.is_file():
                    raise RuntimeError(
                        f"Missing referenced photograph: {photo}"
                    )

            print()
            print("PASS: Recipe photo references verified")

        with closing(sqlite3.connect(database)) as conn:

            with conn:

                conn.execute("""
                    CREATE TABLE restore_verification (
                        result TEXT NOT NULL
                    )
                """)

                conn.execute("""
                    INSERT INTO restore_verification
                    VALUES ('success')
                """)

            result = conn.execute("""
                SELECT result
                FROM restore_verification
            """).fetchone()[0]

            if result != "success":
                raise RuntimeError("Write verification failed")

        print("PASS: Restored database supports writes")

    print("PASS: Temporary restoration removed")
    print()
    print("BACKUP RESTORATION TEST PASSED")
    print("Original family database untouched.")


if __name__ == "__main__":
    verify_backup()
