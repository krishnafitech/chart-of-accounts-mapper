import csv
from pathlib import Path

import pytest

from coamap.cli import main
from coamap.matcher import Account, map_accounts, similarity, tokens, unused_new_accounts

EX = Path(__file__).resolve().parents[1] / "examples"
NEW = [Account("1", "Accounts Payable", "Liability"), Account("2", "Accounts Receivable", "Asset"),
       Account("3", "Rent Expense", "Expense")]


def test_tokens_split_and_drop_stopwords():
    assert tokens("Travel & Entertainment - Domestic") == ["travel", "entertainment", "domestic"]
    assert tokens("Cost of Goods Sold") == ["cost", "goods", "sold"]


def test_synonyms_expand_and_follow_chains_without_looping():
    syn = {"ap": "accounts payable", "gst": "sales tax", "sales": "revenue", "x": "y", "y": "x"}
    assert tokens("AP Trade", syn) == ["accounts", "payable", "trade"]
    assert tokens("GST", syn) == ["revenue", "tax"]
    assert tokens("x", syn) == ["x"]


def test_similarity_bounds():
    assert similarity("Rent Expense", "rent  expense") == 1.0
    assert similarity("Rent", "Payroll") < 0.5
    assert similarity("", "Rent") == 0.0


def test_synonyms_raise_confidence():
    plain = similarity("Rent Exp", "Rent Expense")
    with_syn = similarity("Rent Exp", "Rent Expense", {"exp": "expense"})
    assert with_syn == 1.0 and with_syn > plain


def test_best_runner_up_and_review_flags():
    legacy = [Account("L1", "AP"), Account("L2", "Rent Exp"), Account("L3", "Accounts")]
    m = map_accounts(legacy, NEW, {"ap": "accounts payable", "exp": "expense"}, threshold=0.6, margin=0.05)
    assert m[0].best.code == "1" and m[0].confidence == 1.0 and not m[0].review
    assert m[1].best.code == "3" and m[1].runner_up is not None
    assert m[2].review and "runner-up is close" in m[2].review_reason


def test_unused_new_accounts():
    m = map_accounts([Account("L1", "Rent Expense")], NEW)
    assert [a.code for a in unused_new_accounts(m, NEW)] == ["1", "2"]


def test_cli_end_to_end(tmp_path):
    rc = main(["map", str(EX / "legacy.csv"), str(EX / "new_chart.csv"),
               "--synonyms", str(EX / "synonyms.csv"), "--out", str(tmp_path)])
    assert rc == 0
    with open(tmp_path / "mapping.csv", newline="") as f:
        rows = {r["legacy_code"]: r for r in csv.DictReader(f)}
    assert rows["5000"]["new_code"] == "50000" and rows["5000"]["review"] == "no"
    assert rows["2200"]["new_code"] == "22000"
    assert rows["1000"]["review"] == "yes"
    with open(tmp_path / "unmapped_new_accounts.csv", newline="") as f:
        unused = [r["code"] for r in csv.DictReader(f)]
    assert "31000" in unused and "66000" in unused


def test_missing_columns_is_error(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("code\n1\n")
    assert main(["map", str(bad), str(EX / "new_chart.csv"), "--out", str(tmp_path)]) == 1
