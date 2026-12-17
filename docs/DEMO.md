# Demo

## Scenario

Two local mock stores start with different products. Store A is the source. Store B has an old price for A100, is missing A101 and still contains B999. A102 is already correct.

## Run

```sh
python3 -m unittest
python3 demo.py
```

## Recorded result

Local run on 2026-12-17, Python 3.12.16; source commit `20bb03d56fbf`.

| Product | Before | After |
| --- | --- | --- |
| A100 | 900,000 | 1,200,000 |
| A101 | Missing | Created |
| A102 | Present | Unchanged |
| B999 | Present | Removed |

```text
Before: ['A100', 'A102', 'B999']
After:  ['A100', 'A101', 'A102']
Result: {'created': 1, 'updated': 1, 'skipped': 1, 'deleted': 1}
OK - destination now matches source exactly.
```

All 14 unit tests passed.

![Recorded sync result](preview.png)

## Before connecting a real store

- Use an authorized API and implement its authentication and field mapping.
- Preview changes with dry-run. Use a backup and explicit approval for deletions.
- Test against a staging catalog before allowing writes.

The demo only uses local simulated stores; no real store was connected.
