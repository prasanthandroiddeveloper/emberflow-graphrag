"""Step 3 - VALIDATE: check every row against the ontology rules.

Good rows go to data/valid, bad rows go to data/rejects with a reason.
Files are checked in order, so a later file can only point to things
that passed earlier:  builds -> product_bom (known products) -> supplies (known parts).
"""
import re

import pandas as pd

from etl.config import CLEAN_DIR, REJECT_DIR, VALID_DIR

CODE = re.compile(r"^[A-Z]+-[A-Z0-9]+(-[A-Z0-9]+)*$")


def _is_code(v):
    return isinstance(v, str) and bool(CODE.match(v))


def _has(v):
    return isinstance(v, str) and v.strip() != ""


def _is_pos_int(v):
    return isinstance(v, str) and v.strip().isdigit() and int(v) > 0


def _is_int(v):
    return isinstance(v, str) and v.strip().isdigit()


def _check(df, rules):
    """rules: list of (reason, function(row) -> True if OK). Returns good, bad."""
    reasons = []
    for _, row in df.iterrows():
        failed = [reason for reason, ok in rules if not ok(row)]
        reasons.append("; ".join(failed))
    df = df.assign(reject_reason=reasons)
    good = df[df.reject_reason == ""].drop(columns="reject_reason")
    bad = df[df.reject_reason != ""]
    return good, bad


def validate():
    VALID_DIR.mkdir(parents=True, exist_ok=True)
    REJECT_DIR.mkdir(parents=True, exist_ok=True)

    def read(name):  # empty cells stay as "" so the checks below see them as missing
        return pd.read_csv(CLEAN_DIR / name, dtype=str, keep_default_na=False)

    ok = {}  # name -> valid dataframe
    report = {}

    def run(name, rules):
        good, bad = _check(read(name), rules)
        good.to_csv(VALID_DIR / name, index=False)
        bad.to_csv(REJECT_DIR / name, index=False)
        ok[name] = good
        report[name] = {"valid": len(good), "rejected": len(bad)}

    run("builds.csv", [("bad plant_id", lambda r: _is_code(r.plant_id)),
                       ("missing plant_name", lambda r: _has(r.plant_name)),
                       ("bad product_id", lambda r: _is_code(r.product_id)),
                       ("missing product_name", lambda r: _has(r.product_name))])
    products = set(ok["builds.csv"].product_id)

    run("product_bom.csv", [("unknown product", lambda r: r.product_id in products),
                            ("bad part_no", lambda r: _is_code(r.part_no)),
                            ("missing part_name", lambda r: _has(r.part_name)),
                            ("qty must be a whole number > 0", lambda r: _is_pos_int(r.qty))])
    parts = set(ok["product_bom.csv"].part_no)

    run("supplies.csv", [("bad supplier_id", lambda r: _is_code(r.supplier_id)),
                         ("missing supplier_name", lambda r: _has(r.supplier_name)),
                         ("unknown part", lambda r: r.part_no in parts),
                         ("bad lead_days", lambda r: _is_int(r.lead_days))])

    total_bad = sum(v["rejected"] for v in report.values())
    print("VALIDATE:", report)
    print(f"VALIDATE: {total_bad} rows rejected -> see data/rejects/")
    return report
