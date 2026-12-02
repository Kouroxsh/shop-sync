"""Tests for sync.py, run against the mock shops (no network needed).

Each test gets its own fresh mock servers on ephemeral ports, so tests
cannot interfere with each other.

Usage:  python3 -m unittest test_sync -v
"""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer

from mock_shop import Shop, make_handler
from sync import ShopClient, needs_update, sync


def start_shop(products):
    """Start one mock shop on a free port. Returns (shop, client, server)."""
    shop = Shop(products)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(shop))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    return shop, ShopClient(f"http://127.0.0.1:{port}"), server


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.source_shop, self.source, self.source_server = start_shop(
            [{"sku": "A1", "title": "x", "price": 10, "stock": 2,
              "image_url": "", "published": True}])
        self.dest_shop, self.dest, self.dest_server = start_shop([])

    def tearDown(self):
        self.source_server.shutdown()
        self.dest_server.shutdown()

    def test_create_missing_product(self):
        counts = sync(self.source, self.dest)
        self.assertEqual(counts["created"], 1)
        self.assertEqual(len(self.dest.list_products()), 1)

    def test_no_duplicate_on_second_run(self):
        sync(self.source, self.dest)
        counts = sync(self.source, self.dest)
        self.assertEqual(counts, {"created": 0, "updated": 0, "skipped": 1, "deleted": 0})
        self.assertEqual(len(self.dest.list_products()), 1)

    def test_update_changed_price(self):
        sync(self.source, self.dest)
        self.source_shop.products["A1"]["price"] = 20
        counts = sync(self.source, self.dest)
        self.assertEqual(counts["updated"], 1)
        self.assertEqual(self.dest.list_products()[0]["price"], 20)

    def test_delete_removed_product(self):
        sync(self.source, self.dest)
        self.source_shop.products.clear()
        counts = sync(self.source, self.dest)
        self.assertEqual(counts["deleted"], 1)
        self.assertEqual(self.dest.list_products(), [])

    def test_dry_run_changes_nothing(self):
        counts = sync(self.source, self.dest, dry_run=True)
        self.assertEqual(counts["created"], 1)
        self.assertEqual(self.dest.list_products(), [])

    def test_retry_after_transient_failure(self):
        # The destination fails once with a 500; the sync must still succeed.
        self.dest_shop.fail_next = True
        counts = sync(self.source, self.dest)
        self.assertEqual(counts["created"], 1)

    def test_needs_update(self):
        base = {"title": "x", "price": 10, "stock": 2, "image_url": "", "published": True}
        self.assertFalse(needs_update(base, dict(base)))
        self.assertTrue(needs_update({**base, "stock": 3}, base))


class StubClient:
    """Stand-in shop client returning canned data (no HTTP)."""

    def __init__(self, products):
        self._products = products

    def list_products(self):
        return self._products


class RobustnessTests(unittest.TestCase):
    def test_garbage_200_body_raises(self):
        from http.server import BaseHTTPRequestHandler
        import json as json_module
        from sync import request

        class GarbageHandler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                body = b"<html>not json</html>"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), GarbageHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = "http://127.0.0.1:%d/products" % server.server_address[1]
            with self.assertRaises(json_module.JSONDecodeError):
                request("GET", url, tries=1)
        finally:
            server.shutdown()
            server.server_close()

    def test_sync_rejects_error_dict(self):
        with self.assertRaises(ValueError):
            sync(StubClient({"error": "upstream exploded"}), StubClient([]))

    def test_sync_rejects_product_without_sku(self):
        with self.assertRaises(ValueError) as ctx:
            sync(StubClient([{"title": "no sku", "price": 5}]), StubClient([]))
        self.assertIn("sku", str(ctx.exception))

    def test_sync_rejects_non_list(self):
        with self.assertRaises(ValueError):
            sync(StubClient("not a list"), StubClient([]))

    def test_request_tries_zero_guarded(self):
        import urllib.error
        from sync import request
        # tries=0 used to raise "raise None" (TypeError); now it tries once.
        with self.assertRaises(urllib.error.URLError):
            request("GET", "http://127.0.0.1:9/nope", tries=0)

    def test_mock_post_invalid_json_returns_400(self):
        import json as json_module
        import urllib.error
        import urllib.request
        shop, client, server = start_shop([])
        try:
            req = urllib.request.Request(
                client.base_url + "/products", data=b"{not json",
                method="POST", headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()

    def test_mock_get_with_query_string(self):
        import urllib.request
        shop, client, server = start_shop(
            [{"sku": "A1", "title": "x", "price": 1, "stock": 1,
              "image_url": "", "published": True}])
        try:
            with urllib.request.urlopen(client.base_url + "/products?x=1",
                                       timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(len(json.loads(resp.read())), 1)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
