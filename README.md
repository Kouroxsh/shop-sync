# shop-sync

Syncs two online shops with each other: products, prices, stock, photos and publication status. Written in Python with REST APIs, no extra dependencies.

## Demo

![Recorded local demo result](docs/preview.png)

[Scenario, test results and reproduction steps](docs/DEMO.md).

## Run

```bash
python3 demo.py
```

The demo builds two fake shops, syncs them and shows the result. Use dry-run before syncing real data: sync can delete destination items.

For the tests:

```bash
python3 -m unittest
```

## What's inside

- Compares the two shops by `sku`: unchanged items are skipped, changed ones updated, new ones created, removed ones deleted
- Logs everything it does
- If the server fails mid-sync, it retries a few times (with a longer wait each time)
- A dry-run mode that only shows what would change, without changing anything
- 14 tests

## What it's not

The shops here are fake. For a real shop only the API client layer changes; the sync logic, retry and logging stay the same. Sync is one-way (source to destination).
