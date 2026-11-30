"""ShopBuddy tools. Each one works on its own, without a model, and returns a dict (errors are {"error": ...})."""
import json
import os
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from data_store import all_districts, get_product, get_shop, load_shops

CATEGORIES = ("flowers", "clothing", "accessories")
STOPWORDS = {"a", "an", "the", "for", "and", "or", "of", "in", "to", "with", "i", "need", "want", "find", "me", "some"}
LOW_STOCK_LIMIT = 3          # 1..3 items left counts as "low_stock"
MAX_TEXT = 100               # long strings are cut, inputs are only used for matching
MAX_DAYS_AHEAD = 60          # delivery can be planned at most 60 days ahead
MAX_ORDER_ITEMS = 5
DEFAULT_ORDERS_DIR = Path(__file__).resolve().parents[1] / "outputs" / "orders"


def _now() -> datetime:
    """Current local time. Tests replace this function to get a fixed 'today'."""
    return datetime.now()


def _stem(word: str) -> str:
    """Very small plural -> singular rule: dresses->dress, peonies->peony, roses->rose, dress stays dress."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es") and word[:-2].endswith(("ss", "sh", "ch", "x")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {_stem(w) for w in words if w not in STOPWORDS}


def _stock_status(stock: int) -> str:
    if stock <= 0:
        return "out_of_stock"
    return "low_stock" if stock <= LOW_STOCK_LIMIT else "in_stock"


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_date(text):
    """Strict YYYY-MM-DD parser. Returns a date or None."""
    if not isinstance(text, str):
        return None
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def search_products(query: str = "", category: str = None, max_price: int = None,
                    district: str = None, limit: int = 5) -> dict:
    """Searches the fictional catalogues. Returns {"count": n, "results": [...]} or {"error": ...}."""
    if not isinstance(query, str):
        return {"error": "query must be a string"}
    query = query.strip()[:MAX_TEXT]
    if category is not None:
        if not isinstance(category, str) or category.strip().lower() not in CATEGORIES:
            return {"error": f"unknown category; use one of: {', '.join(CATEGORIES)}"}
        category = category.strip().lower()
    if max_price is not None and (not _is_int(max_price) or max_price <= 0):
        return {"error": "max_price must be a positive whole number (tenge)"}
    if not _is_int(limit) or not 1 <= limit <= 10:
        return {"error": "limit must be a whole number from 1 to 10"}
    if district is not None:
        known = {d.lower(): d for d in all_districts()}
        if not isinstance(district, str) or district.strip().lower() not in known:
            return {"error": f"unknown district; known districts: {', '.join(all_districts())}"}
        district = known[district.strip().lower()]
    wanted = _tokens(query)
    if not wanted and category is None:
        return {"error": "give a search text or a category"}

    results = []
    for shop in load_shops():
        if district and district not in shop["delivery"]["districts"]:
            continue                      # this shop does not deliver to the district
        for p in shop["products"]:
            if category and p["category"] != category:
                continue
            if max_price is not None and p["price_kzt"] > max_price:
                continue
            haystack = " ".join([p["name"], p["category"], p["description"],
                                 *[str(v) for v in p["attributes"].values()]])
            score = len(wanted & _tokens(haystack))
            if wanted and score == 0:
                continue
            results.append((score, p["price_kzt"], {
                "product_id": p["product_id"], "shop_id": shop["shop_id"], "shop_name": shop["name"],
                "name": p["name"], "category": p["category"], "price_kzt": p["price_kzt"],
                "stock_status": _stock_status(p["stock"]), "description": p["description"][:120]}))
    results.sort(key=lambda r: (-r[0], r[1]))
    top = [r[2] for r in results[:limit]]
    return {"count": len(top), "results": top}


def check_stock(shop_id: str, product_id: str, quantity: int = 1) -> dict:
    """Checks availability of one product in one shop."""
    if not isinstance(shop_id, str) or not isinstance(product_id, str):
        return {"error": "shop_id and product_id must be strings"}
    if not _is_int(quantity) or not 1 <= quantity <= 20:
        return {"error": "quantity must be a whole number from 1 to 20"}
    shops = {s["shop_id"] for s in load_shops()}
    if shop_id.strip() not in shops:
        return {"error": f"unknown shop_id '{shop_id[:MAX_TEXT]}'; known shops: {', '.join(sorted(shops))}"}
    product = get_product(shop_id.strip(), product_id.strip())
    if product is None:
        return {"error": f"product '{product_id[:MAX_TEXT]}' not found in shop {shop_id.strip()}"}
    available = product["stock"]
    return {"shop_id": shop_id.strip(), "product_id": product["product_id"], "name": product["name"],
            "status": _stock_status(available), "available": available,
            "requested": quantity, "enough": available >= quantity}


def estimate_delivery(shop_id: str, district: str, date: str, order_total_kzt: int = 0) -> dict:
    """Delivery cost and earliest date for one shop.

    Invalid input (unknown shop or district, bad or past date) -> {"error": ...}.
    A known district that this shop does not serve is a valid answer: possible = False with a reason.
    """
    if not isinstance(shop_id, str) or not isinstance(district, str):
        return {"error": "shop_id and district must be strings"}
    if not _is_int(order_total_kzt) or order_total_kzt < 0:
        return {"error": "order_total_kzt must be a whole number >= 0"}
    shop = get_shop(shop_id.strip())
    if shop is None:
        return {"error": f"unknown shop_id '{shop_id[:MAX_TEXT]}'"}
    known = {d.lower(): d for d in all_districts()}
    if district.strip().lower() not in known:
        return {"error": f"unknown district; known districts: {', '.join(all_districts())}"}
    district = known[district.strip().lower()]
    requested = _parse_date(date)
    if requested is None:
        return {"error": "date must be a real date in YYYY-MM-DD format"}
    now = _now()
    today = now.date()
    if requested < today:
        return {"error": f"date {requested.isoformat()} is in the past (today is {today.isoformat()})"}
    if requested > today + timedelta(days=MAX_DAYS_AHEAD):
        return {"error": f"delivery can be planned at most {MAX_DAYS_AHEAD} days ahead"}

    answer = {"shop_id": shop["shop_id"], "shop_name": shop["name"], "district": district,
              "requested_date": requested.isoformat()}
    rules = shop["delivery"]["districts"].get(district)
    if rules is None:
        served = ", ".join(sorted(shop["delivery"]["districts"]))
        return {**answer, "possible": False,
                "reason": f"{shop['name']} does not deliver to {district}. It delivers to: {served}"}

    min_days = rules["min_days"]
    cutoff = shop["delivery"]["same_day_cutoff"]            # "HH:MM" or null (no same-day delivery)
    if min_days == 0 and (cutoff is None or now.strftime("%H:%M") >= cutoff):
        min_days = 1                                       # too late for same-day delivery
    earliest = today + timedelta(days=min_days)
    free_from = shop["delivery"]["free_delivery_from_kzt"]
    cost = 0 if order_total_kzt >= free_from else rules["cost_kzt"]
    answer.update({"possible": requested >= earliest, "earliest_date": earliest.isoformat(),
                   "cost_kzt": cost, "free_delivery_from_kzt": free_from})
    if not answer["possible"]:
        answer["reason"] = f"the earliest possible delivery date is {earliest.isoformat()}"
    return answer


def create_order_draft(user_id: str, items: list, district: str, date: str, confirmed: bool = False) -> dict:
    """Saves a LOCAL order draft as JSON. Nothing is sent to a shop and nothing is paid.

    user_id and confirmed are set by the PROGRAM after the user approved, never by the model.
    """
    if confirmed is not True:
        return {"created": False, "error": "the user has not confirmed this order; nothing was created"}
    if not isinstance(user_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", user_id):
        return {"error": "invalid user_id"}
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ORDER_ITEMS:
        return {"error": f"items must be a list with 1 to {MAX_ORDER_ITEMS} entries"}
    for item in items:
        if not isinstance(item, dict) or not {"shop_id", "product_id", "quantity"} <= set(item):
            return {"error": "each item needs shop_id, product_id and quantity"}

    problems, lines, subtotal_by_shop = [], [], {}
    for item in items:
        stock = check_stock(item["shop_id"], item["product_id"], item["quantity"])
        if "error" in stock:
            problems.append(stock["error"])
            continue
        if not stock["enough"]:
            problems.append(f"{stock['name']} ({stock['product_id']}): only {stock['available']} available, "
                            f"{stock['requested']} requested")
            continue
        price = get_product(stock["shop_id"], stock["product_id"])["price_kzt"]
        line_total = price * item["quantity"]
        lines.append({"shop_id": stock["shop_id"], "product_id": stock["product_id"], "name": stock["name"],
                      "quantity": item["quantity"], "unit_price_kzt": price, "line_total_kzt": line_total})
        subtotal_by_shop[stock["shop_id"]] = subtotal_by_shop.get(stock["shop_id"], 0) + line_total

    deliveries = []
    for shop_id, subtotal in subtotal_by_shop.items():   # one delivery per shop
        d = estimate_delivery(shop_id, district, date, subtotal)
        if "error" in d:
            problems.append(d["error"])
        elif not d["possible"]:
            problems.append(f"{d['shop_name']}: {d['reason']}")
        else:
            deliveries.append({"shop_id": shop_id, "cost_kzt": d["cost_kzt"], "date": d["requested_date"]})
    if problems:
        return {"created": False, "problems": problems}

    items_total = sum(line["line_total_kzt"] for line in lines)
    delivery_total = sum(d["cost_kzt"] for d in deliveries)
    order_id = f"ORD-{_now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    draft = {"order_id": order_id, "status": "draft (not sent to the shop, not paid)",
             "user_id": user_id, "district": district.strip(), "date": date.strip(),
             "items": lines, "deliveries": deliveries, "items_total_kzt": items_total,
             "delivery_total_kzt": delivery_total, "total_kzt": items_total + delivery_total,
             "created_at": _now().isoformat(timespec="seconds")}
    out_dir = Path(os.environ.get("SHOPBUDDY_ORDERS_DIR") or DEFAULT_ORDERS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{order_id}.json"
    path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"created": True, "order_id": order_id, "path": str(path), "items_total_kzt": items_total,
            "delivery_total_kzt": delivery_total, "total_kzt": items_total + delivery_total}
