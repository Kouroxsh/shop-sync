"""One-way product sync between two shop APIs (source -> destination).

What it does, in order:
    1. Reads every product from the source shop and the destination shop.
    2. For each source product: create it in the destination if it is
       missing, update it if price / stock / title / image / published
       changed, and skip it if it is already identical.
    3. Deletes destination products that no longer exist in the source,
       so the two shops cannot drift apart.
    4. Never creates a duplicate: products are matched by "sku", and the
       destination upserts on that key.

Reliability:
    - Every request is retried (3 tries, exponential back-off) when the
      shop answers 5xx or the connection drops, so a short outage does
      not lose data.
    - Every action is logged (created / updated / skipped / deleted),
      to stdout and to sync.log.
    - --dry-run prints what WOULD change without changing anything.

Only the standard library is used. Against a real platform (Mixxin),
only the small client below changes -- the diff / retry / log logic
stays the same.

Usage:
    python3 sync.py http://127.0.0.1:8001 http://127.0.0.1:8002
    python3 sync.py http://127.0.0.1:8001 http://127.0.0.1:8002 --dry-run
"""

import argparse
import json
import logging
import time
import urllib.error
import urllib.request

FIELDS = ("title", "price", "stock", "image_url", "published")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("sync.log"), logging.StreamHandler()],
)
log = logging.getLogger("sync")


def request(method, url, payload=None, tries=3):
    """One HTTP request with retries on 5xx / connection errors.

    4xx errors are not retried: they mean the request itself is wrong.
    A 200 with a body that is not JSON is retried too (a proxy or a
    broken server page), then raised like any other failure.
    """
    tries = max(1, tries)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    last_error = None
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last_error = exc
        if attempt < tries:
            time.sleep(2 ** (attempt - 1))  # 1s, then 2s
    raise last_error


class ShopClient:
    """Thin wrapper over one shop's REST API."""

    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def list_products(self):
        return request("GET", f"{self.base_url}/products")

    def create(self, product):
        return request("POST", f"{self.base_url}/products", product)

    def update(self, product):
        return request("PUT", f"{self.base_url}/products/{product['sku']}", product)

    def delete(self, sku):
        return request("DELETE", f"{self.base_url}/products/{sku}")


def needs_update(source, dest):
    """True when any synced field differs; identical products are skipped."""
    return any(source.get(f) != dest.get(f) for f in FIELDS)


def _validate_products(products, which):
    """Fail fast with a clear message when a shop answers something that
    is not a list of products. Silently skipping bad rows would be worse:
    a missing sku could make the sync delete real products."""
    if not isinstance(products, list):
        raise ValueError("%s: expected a JSON list of products, got %s"
                         % (which, type(products).__name__))
    for product in products:
        if not isinstance(product, dict) or "sku" not in product:
            raise ValueError("%s: product without sku: %r" % (which, product))


def sync(source, dest, dry_run=False):
    """Sync source -> dest. Returns a count of what happened."""
    source_list = source.list_products()
    dest_list = dest.list_products()
    _validate_products(source_list, "source")
    _validate_products(dest_list, "dest")
    source_products = {p["sku"]: p for p in source_list}
    dest_products = {p["sku"]: p for p in dest_list}
    counts = {"created": 0, "updated": 0, "skipped": 0, "deleted": 0}

    for sku, product in source_products.items():
        existing = dest_products.get(sku)
        if existing is None:
            log.info("create %s", sku)
            if not dry_run:
                dest.create(product)
            counts["created"] += 1
        elif needs_update(product, existing):
            log.info("update %s", sku)
            if not dry_run:
                dest.update(product)
            counts["updated"] += 1
        else:
            counts["skipped"] += 1

    for sku in dest_products:
        if sku not in source_products:
            log.info("delete %s (gone from source)", sku)
            if not dry_run:
                dest.delete(sku)
            counts["deleted"] += 1

    log.info("done: %s", counts)
    return counts


def main():
    parser = argparse.ArgumentParser(description="Sync products from one shop to another.")
    parser.add_argument("source", help="source shop base URL, e.g. http://127.0.0.1:8001")
    parser.add_argument("dest", help="destination shop base URL, e.g. http://127.0.0.1:8002")
    parser.add_argument("--dry-run", action="store_true",
                        help="only report what would change")
    args = parser.parse_args()
    sync(ShopClient(args.source), ShopClient(args.dest), dry_run=args.dry_run)


if __name__ == "__main__":
    main()
