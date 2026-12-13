"""Step 2 - CLEAN: fix the formats with pandas.

- Codes like 'b6204', 'B 6204', 'pl pun'  ->  'B-6204', 'B-6204', 'PL-PUN'
- Extra spaces in names                   ->  single spaces
- Exact duplicate rows                    ->  dropped
"""
import re

import pandas as pd

from etl.config import CLEAN_DIR, FILES, STAGING_DIR

# Which columns hold codes, per file
CODE_COLS = {
    "builds.csv": ["plant_id", "product_id"],
    "product_bom.csv": ["product_id", "part_no"],
    "supplies.csv": ["supplier_id", "part_no"],
}

# Code prefixes from the ontology (longest first), used to put the dash back:
# 'PMP200' -> 'PMP-200', 'SUP02' -> 'SUP-02'
PREFIXES = sorted(["PL", "PMP", "MTR", "IMP", "B", "SUP"], key=len, reverse=True)


def clean_code(value):
    if pd.isna(value) or str(value).strip() == "":
        return None
    code = re.sub(r"[\s_]+", "-", str(value).strip().upper())
    if "-" not in code:
        for prefix in PREFIXES:
            if code.startswith(prefix) and len(code) > len(prefix):
                return f"{prefix}-{code[len(prefix):]}"
    return code


def clean():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    report = {}
    for name in FILES:
        df = pd.read_csv(STAGING_DIR / name, dtype=str, keep_default_na=False)
        before = len(df)
        for col in df.columns:  # trim spaces everywhere, collapse double spaces
            df[col] = df[col].str.strip().str.replace(r"\s{2,}", " ", regex=True)
        for col in CODE_COLS.get(name, []):
            df[col] = df[col].map(clean_code)
        df = df.drop_duplicates()
        df.to_csv(CLEAN_DIR / name, index=False)
        report[name] = {"in": before, "out": len(df), "duplicates_dropped": before - len(df)}
    print("CLEAN:", report)
    return report
