"""Suggest a legacy to new chart of accounts mapping from CSV files."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .matcher import Account, map_accounts, read_csv, read_synonyms, unused_new_accounts


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="coamap", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("map", help="score matches and write the mapping")
    m.add_argument("legacy", help="CSV with code,name")
    m.add_argument("new", help="CSV with code,name,type")
    m.add_argument("--synonyms", help="optional CSV with term,means")
    m.add_argument("--threshold", type=float, default=0.6, help="flag matches below this confidence")
    m.add_argument("--margin", type=float, default=0.05, help="flag when the runner-up is this close")
    m.add_argument("--out", default="out")
    a = p.parse_args(argv)

    try:
        legacy = [Account(r["code"], r["name"]) for r in read_csv(a.legacy, ["code", "name"])]
        new = [Account(r["code"], r["name"], r["type"]) for r in read_csv(a.new, ["code", "name", "type"])]
        syn = read_synonyms(a.synonyms)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if not new:
        print("error: the new chart is empty", file=sys.stderr)
        return 1

    matches = map_accounts(legacy, new, syn, a.threshold, a.margin)
    unused = unused_new_accounts(matches, new)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "mapping.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["legacy_code", "legacy_name", "new_code", "new_name", "new_type", "confidence",
                    "runner_up_code", "runner_up_name", "runner_up_confidence", "review", "review_reason"])
        for x in matches:
            b, r = x.best, x.runner_up
            w.writerow([x.legacy.code, x.legacy.name, b.code if b else "", b.name if b else "",
                        b.type if b else "", f"{x.confidence:.2f}", r.code if r else "", r.name if r else "",
                        f"{x.runner_up_confidence:.2f}", "yes" if x.review else "no", x.review_reason])
    with open(out / "unmapped_new_accounts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "type"])
        w.writerows([u.code, u.name, u.type] for u in unused)
    flagged = sum(x.review for x in matches)
    print(f"{len(matches)} legacy accounts, {flagged} to review, {len(unused)} new accounts with no mapping -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
