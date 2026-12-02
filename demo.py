"""Run the demo end to end: two mock shops, one sync, visible result.

Shop A (source) has 3 products. Shop B (destination) starts out of date:
one product has an old price, one is missing, and one extra product
that no longer exists in A. After the sync, B matches A exactly.

Usage:  python3 demo.py
"""

import threading
import time

from mock_shop import Shop, serve
from sync import ShopClient, sync

SOURCE_PRODUCTS = [
    {"sku": "A100", "title": "کفش ورزشی", "price": 1200000, "stock": 5,
     "image_url": "https://example.com/a100.jpg", "published": True},
    {"sku": "A101", "title": "کلاه", "price": 350000, "stock": 12,
     "image_url": "https://example.com/a101.jpg", "published": True},
    {"sku": "A102", "title": "کیف", "price": 800000, "stock": 0,
     "image_url": "https://example.com/a102.jpg", "published": False},
]

# B is stale on purpose: A100 has the old price, A101 is missing,
# and B999 was deleted from A but is still sitting in B.
DEST_PRODUCTS = [
    {"sku": "A100", "title": "کفش ورزشی", "price": 900000, "stock": 5,
     "image_url": "https://example.com/a100.jpg", "published": True},
    {"sku": "A102", "title": "کیف", "price": 800000, "stock": 0,
     "image_url": "https://example.com/a102.jpg", "published": False},
    {"sku": "B999", "title": "قدیمی", "price": 1000, "stock": 1,
     "image_url": "", "published": True},
]


def start(shop, port):
    thread = threading.Thread(target=serve, args=(shop, port), daemon=True)
    thread.start()
    return thread


def main():
    shop_a = Shop(SOURCE_PRODUCTS)
    shop_b = Shop(DEST_PRODUCTS)
    start(shop_a, 8001)
    start(shop_b, 8002)
    time.sleep(0.3)  # let the servers come up

    dest = ShopClient("http://127.0.0.1:8002")
    print("Before:", sorted(p["sku"] for p in dest.list_products()))
    counts = sync(ShopClient("http://127.0.0.1:8001"), dest)
    print("After: ", sorted(p["sku"] for p in dest.list_products()))
    print("Result:", counts)
    assert sorted(p["sku"] for p in dest.list_products()) == ["A100", "A101", "A102"]
    assert next(p for p in dest.list_products() if p["sku"] == "A100")["price"] == 1200000
    print("OK - destination now matches source exactly.")


if __name__ == "__main__":
    main()
