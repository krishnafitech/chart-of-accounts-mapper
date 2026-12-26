# chart-of-accounts-mapper

Suggests a mapping from a legacy chart of accounts to a new chart by comparing account names. For each legacy account it gives the best match, a confidence from 0 to 1 and the runner-up, flags weak or close matches for review, and lists new accounts that nothing maps to.

It does not connect to any system. It reads CSV files you prepare, for example from a general ledger or planning system export, and writes CSV files.

## How it scores

- Names are lower-cased and split on anything that is not a letter or digit. Small words (and, of, the and similar) are dropped.
- An optional synonyms file expands abbreviations, for example `exp` to `expense` or `ap` to `accounts payable`. Chains are followed (`gst` to `sales tax` to `revenue tax`), and the same expansion is applied to both charts.
- Confidence is the average of two measures: Jaccard overlap of the word sets, and the difflib ratio of the sorted words joined as text.
- A match is flagged for review when confidence is below 0.6 or the runner-up is within 0.05 of the best.
- Ties go to the lower new account code.

## Install

```
pip install -e .
```

## Use

```
coamap map examples/legacy.csv examples/new_chart.csv --synonyms examples/synonyms.csv --out out
coamap map legacy.csv new_chart.csv --threshold 0.7 --margin 0.1 --out out
```

Writes `out/mapping.csv` (legacy account, best match, confidence, runner-up, review flag and reason) and `out/unmapped_new_accounts.csv`.

## Input files

Legacy CSV columns: `code, name`

New chart CSV columns: `code, name, type`

Synonyms CSV columns (optional): `term, means`. Terms are single words. `means` can be one or more words.

The files in `examples/` are invented sample data.

## Tests

```
pip install pytest
pytest -q
```

## Limits

- Only names are compared. Account type, sign, balances and codes are not used to score.
- Each legacy account gets one target. Splits (one legacy account to many new accounts) need a manual decision.
- The synonyms file does most of the work on abbreviations. Without it, short names such as `A/P` score poorly.
- Every suggestion needs a finance review before it is used in a migration.

## License

Copyright (c) 2026 krishnafitech. All rights reserved.

You may read this code and run it for your own learning and evaluation. You may not redistribute it, sell it or reuse it in other software without written permission. See [LICENSE](LICENSE).
