"""Run all ten HTTP tools against an isolated, freshly seeded copy of the starter store."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import requests
import tools

ROOT = Path(__file__).resolve().parents[1]


class StoreJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        env = {**os.environ, "ECOMMERCE_DB": str(Path(temp.name) / "store.db")}
        subprocess.run([sys.executable, "backend/seed_data.py"], cwd=ROOT, env=env, check=True)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        previous = tools.BASE_URL
        tools.BASE_URL = f"http://127.0.0.1:{port}"
        cls.addClassCleanup(setattr, tools, "BASE_URL", previous)
        worker = (
            "import sys,threading,uvicorn;sys.path.insert(0,'backend');"
            "server=uvicorn.Server(uvicorn.Config('main:app',host='127.0.0.1',port=int(sys.argv[1]),log_level='error'));"
            "threading.Thread(target=lambda: (sys.stdin.readline(),setattr(server,'should_exit',True)),daemon=True).start();"
            "server.run()"
        )
        process = subprocess.Popen([sys.executable, "-c", worker, str(port)], cwd=ROOT, env=env,
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        cls.addClassCleanup(lambda: process.communicate(input=b"stop\n", timeout=15))
        for _ in range(100):
            try:
                if requests.get(tools.BASE_URL + "/categories", timeout=1).ok:
                    return
            except requests.ConnectionError:
                pass
            time.sleep(0.1)
        raise RuntimeError("Local backend did not start")

    def test_shopping_and_isolation(self):
        tools.customer.set("alice")
        self.assertEqual(len(tools.list_categories()["data"]), 3)
        keyboard = tools.search_products("Keyboard", in_stock_only=True)["data"][0]
        mouse = tools.search_products("Mouse")["data"][0]
        self.assertFalse(tools.checkout_cart("self", "Maadi")["ok"])
        sold_out = tools.search_products("Waterproof")["data"][0]
        self.assertFalse(tools.add_item_to_cart("self", sold_out["id"])["ok"])
        cart_line = tools.add_item_to_cart("self", keyboard["id"])["data"]["id"]
        tools.customer.set("bob")
        self.assertEqual(tools.get_customer_cart("alice")["data"]["total_items"], 0)
        self.assertFalse(tools.remove_cart_item(cart_line)["ok"])
        tools.customer.set("alice")
        self.assertTrue(tools.remove_cart_item(cart_line)["ok"])
        for product in (keyboard, mouse):
            self.assertTrue(tools.add_item_to_cart("self", product["id"])["ok"])
        self.assertEqual(tools.get_customer_cart("self")["data"]["total_price"], 139.98)
        order = tools.checkout_cart("self", "Maadi")["data"]
        self.assertEqual(order["shipping_address"], "Maadi")
        self.assertEqual(tools.track_order(order["id"])["data"]["status"], "pending")
        self.assertEqual(tools.get_customer_cart("self")["data"]["total_items"], 0)
        tools.customer.set("bob")
        self.assertFalse(tools.track_order(order["id"])["ok"])
        self.assertFalse(tools.cancel_order(order["id"])["ok"])
        tools.customer.set("alice")
        for product in (keyboard, mouse):
            self.assertEqual(tools.get_product_details(product["id"])["data"]["stock"], product["stock"] - 1)
        for _ in range(2):
            self.assertEqual(tools.cancel_order(order["id"])["data"]["status"], "cancelled")
        for product in (keyboard, mouse):
            self.assertEqual(tools.get_product_details(product["id"])["data"]["stock"], product["stock"])
        tools.add_item_to_cart("self", keyboard["id"])
        self.assertTrue(tools.clear_customer_cart("self")["ok"])
        self.assertEqual(tools.get_customer_cart("self")["data"]["items"], [])
