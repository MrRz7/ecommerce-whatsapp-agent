"""Ten typed HTTP tools for the CodeMZ store. The agent binds the owner per turn."""
import logging
import os
from contextvars import ContextVar
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()
BASE_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
customer: ContextVar[str] = ContextVar("verified_customer")
log = logging.getLogger("store.tools")


def _request(method: str, path: str, **kwargs) -> dict:
    try:
        response = requests.request(method, BASE_URL + path, timeout=(4, 15), **kwargs)
        log.info("%s %s -> %s", method, path.split("/")[1], response.status_code)
        data = response.json()
        if response.ok:
            return {"ok": True, "data": data}
        return {"ok": False, "error": data.get("detail", "Store rejected the request")}
    except (requests.RequestException, ValueError):
        return {"ok": False, "error": "Store response unavailable. The outcome of a write may be unknown."}


def list_categories() -> dict:
    """List all current store categories and their identifiers."""
    return _request("GET", "/categories")


def search_products(keyword: str = "", category_id: int | None = None, in_stock_only: bool = False) -> dict:
    """Find products by English name, optional category ID and availability. Results include current price and stock."""
    return _request("GET", "/products", params={"search": keyword, "category_id": category_id, "in_stock_only": in_stock_only})


def get_product_details(product_id: int) -> dict:
    """Read one catalog product by its verified ID, including description, stock and price."""
    return _request("GET", f"/products/{product_id}")


def get_customer_cart(customer_name: str) -> dict:
    """Read the current shopper's cart with line IDs, quantities, prices and total. Use self for customer_name."""
    return _request("GET", "/cart/" + quote(customer.get(), safe=""))


def add_item_to_cart(customer_name: str, product_id: int, quantity: int = 1) -> dict:
    """Add the requested positive quantity of a verified product to this shopper's cart. Use self for customer_name."""
    return _request("POST", "/cart/items", json={"customer_name": customer.get(), "product_id": product_id, "quantity": quantity})


def remove_cart_item(item_id: int) -> dict:
    """Remove one cart line using its cart item ID from the current shopper's cart."""
    return _request("DELETE", f"/cart/items/{item_id}", params={"customer_name": customer.get()})


def clear_customer_cart(customer_name: str) -> dict:
    """Empty the current shopper's cart on explicit request. Use self for customer_name."""
    return _request("DELETE", "/cart/" + quote(customer.get(), safe=""))


def checkout_cart(customer_name: str, shipping_address: str) -> dict:
    """Place the current shopper's order using the supplied delivery address. Use self for customer_name."""
    if not shipping_address.strip():
        return {"ok": False, "error": "Please provide a delivery address"}
    return _request("POST", "/orders/checkout", json={"customer_name": customer.get(), "shipping_address": shipping_address.strip()})


def track_order(order_id: int) -> dict:
    """Look up the current shopper's order by ID and read its actual fulfillment status."""
    return _request("GET", f"/orders/{order_id}", params={"customer_name": customer.get()})


def cancel_order(order_id: int) -> dict:
    """Cancel the current shopper's eligible order when requested and return its updated status."""
    return _request("PUT", f"/orders/{order_id}/cancel", params={"customer_name": customer.get()})


CATALOG = [list_categories, search_products, get_product_details, get_customer_cart, add_item_to_cart,
           remove_cart_item, clear_customer_cart, checkout_cart, track_order, cancel_order]
