"""A tiny in-memory shop API, standing in for a real shop (e.g. Mixxin).

Only the standard library is used, so it runs anywhere with Python 3.

Endpoints (JSON):
    GET    /products            list all products
    GET    /products/<sku>      one product
    POST   /products            create (body must include "sku")
    PUT    /products/<sku>      update
    DELETE /products/<sku>      delete

A product looks like:
    {"sku": "A100", "title": "...", "price": 120000,
     "stock": 5, "image_url": "https://...", "published": true}

Run it directly to try it out:
    python3 mock_shop.py 8001
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Shop:
    """The shop's data. Kept in memory on purpose: this is a demo."""

    def __init__(self, products):
        # Keyed by sku, so the same product can never be stored twice.
        self.products = {p["sku"]: dict(p) for p in products}
        # Set to True to make the next request fail with a 500,
        # so the syncer's retry can be demonstrated / tested.
        self.fail_next = False


def make_handler(shop):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the demo output clean
            pass

        def _send(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _path_parts(self):
            # Query strings are not part of the route.
            return self.path.split("?", 1)[0].strip("/").split("/")

        def _read_json(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ValueError("bad Content-Length")
            if not length:
                return {}
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ValueError("invalid JSON body: %s" % exc)

        def _maybe_fail(self):
            if shop.fail_next:
                shop.fail_next = False
                self._send(500, {"error": "temporary failure (demo)"})
                return True
            return False

        def do_GET(self):
            if self._maybe_fail():
                return
            parts = self._path_parts()
            if parts == ["products"]:
                self._send(200, list(shop.products.values()))
            elif len(parts) == 2 and parts[0] == "products":
                product = shop.products.get(parts[1])
                if product is None:
                    self._send(404, {"error": "not found"})
                else:
                    self._send(200, product)
            else:
                self._send(404, {"error": "unknown endpoint"})

        def do_POST(self):
            if self._maybe_fail():
                return
            if self._path_parts() != ["products"]:
                self._send(404, {"error": "unknown endpoint"})
                return
            try:
                product = self._read_json()
            except ValueError as exc:
                self._send(400, {"error": str(exc)})
                return
            if "sku" not in product:
                self._send(400, {"error": "sku is required"})
                return
            # Upsert by sku: creating the same sku twice never duplicates it.
            shop.products[product["sku"]] = product
            self._send(201, product)

        def do_PUT(self):
            if self._maybe_fail():
                return
            parts = self._path_parts()
            if len(parts) != 2 or parts[0] != "products":
                self._send(404, {"error": "unknown endpoint"})
                return
            try:
                product = self._read_json()
            except ValueError as exc:
                self._send(400, {"error": str(exc)})
                return
            product["sku"] = parts[1]
            shop.products[parts[1]] = product
            self._send(200, product)

        def do_DELETE(self):
            if self._maybe_fail():
                return
            parts = self._path_parts()
            if len(parts) != 2 or parts[0] != "products":
                self._send(404, {"error": "unknown endpoint"})
                return
            shop.products.pop(parts[1], None)
            self._send(200, {"deleted": parts[1]})

    return Handler


def serve(shop, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(shop))
    server.serve_forever()


if __name__ == "__main__":
    import sys

    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    serve(Shop([{"sku": "A100", "title": "نمونه", "price": 100000,
                 "stock": 3, "image_url": "", "published": True}]), port)
