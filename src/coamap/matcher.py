"""Score legacy-to-new account matches by name similarity."""
from __future__ import annotations

import csv
import difflib
import re
from dataclasses import dataclass
from pathlib import Path

STOPWORDS = frozenset({"and", "of", "the", "for", "to", "in", "on", "a"})


@dataclass(frozen=True)
class Account:
    code: str
    name: str
    type: str = ""


@dataclass
class Match:
    legacy: Account
    best: Account | None
    confidence: float
    runner_up: Account | None
    runner_up_confidence: float
    review: bool
    review_reason: str


def read_csv(path: str | Path, need: list[str]) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in need if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(missing)}")
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]


def read_synonyms(path: str | Path | None) -> dict[str, str]:
    """Map each term to its replacement words, for example 'exp' -> 'expense'."""
    if not path:
        return {}
    return {r["term"].lower(): r["means"].lower() for r in read_csv(path, ["term", "means"]) if r["term"]}


def tokens(name: str, synonyms: dict[str, str] | None = None) -> list[str]:
    """Lower case, split on anything that is not a letter or digit, expand synonyms, drop stopwords."""
    synonyms = synonyms or {}

    def expand(word: str, seen: frozenset[str]) -> list[str]:
        # Follow chains such as gst -> sales tax -> revenue tax, stopping on loops.
        if word not in synonyms or word in seen:
            return [word]
        return [y for x in synonyms[word].split() for y in expand(x, seen | {word})]

    out: list[str] = []
    for w in re.split(r"[^a-z0-9]+", name.lower()):
        if w:
            out.extend(x for x in expand(w, frozenset()) if x not in STOPWORDS)
    return out


def similarity(a: str, b: str, synonyms: dict[str, str] | None = None) -> float:
    """Average of Jaccard token overlap and difflib ratio on the cleaned names, from 0 to 1."""
    ta, tb = tokens(a, synonyms), tokens(b, synonyms)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    jaccard = len(sa & sb) / len(sa | sb)
    ratio = difflib.SequenceMatcher(None, " ".join(sorted(sa)), " ".join(sorted(sb))).ratio()
    return round((jaccard + ratio) / 2, 4)


def map_accounts(legacy: list[Account], new: list[Account], synonyms: dict[str, str] | None = None,
                 threshold: float = 0.6, margin: float = 0.05) -> list[Match]:
    """Find the best and runner-up new account for each legacy account."""
    out = []
    for la in legacy:
        scored = sorted(((similarity(la.name, na.name, synonyms), na) for na in new),
                        key=lambda x: (-x[0], x[1].code))
        best = scored[0] if scored else (0.0, None)
        second = scored[1] if len(scored) > 1 else (0.0, None)
        reasons = []
        if best[1] is None or best[0] < threshold:
            reasons.append(f"confidence below {threshold}")
        if second[1] is not None and best[0] - second[0] < margin:
            reasons.append("runner-up is close")
        out.append(Match(la, best[1], best[0], second[1], second[0], bool(reasons), "; ".join(reasons)))
    return out


def unused_new_accounts(matches: list[Match], new: list[Account]) -> list[Account]:
    """New accounts that are not the best match of any legacy account."""
    used = {m.best.code for m in matches if m.best is not None}
    return [a for a in new if a.code not in used]
