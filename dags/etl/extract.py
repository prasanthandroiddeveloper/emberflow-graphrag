"""Step 1 - EXTRACT: copy today's files from the source systems into staging.

In a real plant this step would call the ERP API, query the MES database, etc.
Here the "source systems" are the CSV files in data/raw.
"""
import shutil

from etl.config import FILES, RAW_DIR, STAGING_DIR


def extract():
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name in FILES:
        src = RAW_DIR / name
        if not src.exists():
            raise FileNotFoundError(f"Source file missing: {src}")
        shutil.copy(src, STAGING_DIR / name)
        counts[name] = sum(1 for _ in open(src, encoding="utf-8")) - 1
    print("EXTRACT rows per file:", counts)
    return counts
