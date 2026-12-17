# shop-sync

Syncs two online shops with each other: products, prices, stock, photos and publication status. Written in Python with REST APIs, no extra dependencies.

## Business use case

Merchants who manage multiple storefronts may need to keep product information and inventory consistent. This prototype demonstrates how one store can serve as the source of truth for another.

**Demo walkthrough:** run the local demo to see two simulated shops synchronize. Use dry-run mode when evaluating an integration, particularly because synchronization can delete destination items. An authorized real-store API integration would need to be implemented and tested before production use.

## Run

```bash
python3 demo.py
```

The demo builds two fake shops, syncs them and shows the result. For the tests:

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
