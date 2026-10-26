"""Seed or rebuild the SQLite wine catalog from reference_wines.json."""

from pathlib import Path
from app.data.db import SqliteWineDatabase

if __name__ == "__main__":
    db = SqliteWineDatabase()
    count = db.rebuild_catalog()
    print(f"[✓] Successfully built catalog with {count} wines in {db.catalog_db_path}")
