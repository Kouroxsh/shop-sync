# shop-sync

I needed a way to keep two shops in sync — products, prices, stock, photos, whether something is published or not. So this is it: a small Python script that talks to two shop APIs and makes the second one match the first. No dependencies, just Python.

```bash
python3 demo.py
```

That spins up two fake shops, syncs them and prints what happened. Tests are plain unittest:

```bash
python3 -m unittest
```

Everything is matched by `sku`. If something didn't change it's left alone, if it changed it gets updated, new stuff gets created and removed stuff gets deleted. Every step is logged, and if the server errors halfway through it retries a few times, waiting a bit longer each time. There's also a `--dry-run` that just tells you what would change, without changing anything.

One thing to know: the shops here are fake, they exist so you can see it run. Point it at a real shop and only the API client changes — the sync itself stays the same. And it only syncs one way, source to destination.
