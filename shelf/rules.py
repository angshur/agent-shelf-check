"""Field rules for OpenAI's commerce product feed.

Written from the public "Product feed schema" page (developers.openai.com/commerce/specs/feed),
read on 2026-12-22. This is an independent checker, not an OpenAI tool; the spec page has no
version number, so re-check it before relying on a rule.

Each check returns a list of Issue(level, field, message):
    error    the row is rejected, or a required field is unusable
    dropped  the value is ignored and the field treated as missing
    gap      allowed, but a shopping agent loses an answer it could have given
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class Issue:
    level: str
    field: str
    message: str


REQUIRED = ["item_id", "title", "description", "url", "brand", "seller_name",
            "image_url", "availability", "price", "target_countries"]

ALIASES = {"id": "item_id", "sku": "item_id", "item_group_id": "group_id",
           "enable_search": "is_eligible_search", "enable_checkout": "is_eligible_checkout",
           "is_eligible_ads": "is_ads_eligible", "return_window": "return_deadline_in_days"}

AVAILABILITY = {"in_stock", "out_of_stock", "pre_order", "backorder", "unknown"}
CONDITION = {"new", "refurbished", "used"}
GENDER = {"male", "female", "unisex"}
AGE_GROUP = {"newborn", "infant", "toddler", "kids", "adult"}
DIM_UNITS = {"in", "cm", "ft", "m", "mm"}
WEIGHT_UNITS = {"g", "kg", "oz", "lb"}
PLACEHOLDERS = {"null", "none", "n/a", "na", "unknown", "tbd", "-"}
MONEY = re.compile(r"^(\d+)(?:\.(\d+))?\s([A-Z]{3})$")
DECIMAL = re.compile(r"^\d+(\.\d+)?$")
COUNTRY = re.compile(r"^[A-Z]{2}$")


def normalise(row: dict) -> dict:
    """Apply the spec's aliases; the primary name wins when both are present."""
    out = {}
    for k, v in row.items():
        k = k.strip()
        if isinstance(v, str):
            v = v.strip()
        if v in ("", None):
            continue
        p = ALIASES.get(k, k)
        if p in out and p != k:
            continue
        out[p] = v
    return out


def is_url(v) -> bool:
    if not isinstance(v, str):
        return False
    u = urlparse(v)
    return u.scheme in ("http", "https") and bool(u.netloc)


def gtin_ok(g: str) -> bool:
    if not re.fullmatch(r"\d{8}|\d{12}|\d{13}|\d{14}", g):
        return False
    body, check = g[:-1], int(g[-1])
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def parse_money(v) -> tuple[float, str] | None:
    m = MONEY.match(v) if isinstance(v, str) else None
    if not m:
        return None
    whole, frac, cur = m.groups()
    if cur == "USD" and (frac is None or len(frac) != 2):
        return None
    amount = float(f"{whole}.{frac or 0}")
    return (amount, cur) if amount >= 0 else None


def as_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v in ("true", "false"):
        return v == "true"
    return None


def as_list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        try:
            j = json.loads(v)
            if isinstance(j, list):
                return j
        except json.JSONDecodeError:
            pass
        return [x.strip() for x in v.split(",") if x.strip()]
    return None


def as_obj(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        try:
            j = json.loads(v)
            return j if isinstance(j, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def check_row(r: dict) -> list[Issue]:
    I: list[Issue] = []
    add = lambda lvl, f, m: I.append(Issue(lvl, f, m))

    for f in REQUIRED:
        if f not in r:
            add("error", f, "required field missing")
    for f, v in r.items():
        if isinstance(v, str) and v.lower() in PLACEHOLDERS and not (f == "availability" and v == "unknown"):
            add("error" if f in REQUIRED else "dropped", f, f'placeholder value "{v}" is not allowed; omit the field instead')

    if "title" in r and len(str(r["title"])) > 150:
        add("gap", "title", f"{len(r['title'])} characters; aim for 150 or fewer")
    if "description" in r and len(str(r["description"])) > 5000:
        add("gap", "description", "over 5,000 characters")
    if "description" in r and re.search(r"<[a-z]+[^>]*>", str(r["description"]), re.I):
        add("gap", "description", "contains HTML; the spec asks for plain text")
    for f in ("url", "image_url"):
        if f in r and not is_url(r[f]):
            add("error", f, "must be an absolute http(s) URL")
    if "image_url" in r and is_url(r["image_url"]) and not re.search(r"\.(jpe?g|png)(\?|$)", r["image_url"], re.I):
        add("gap", "image_url", "should be a direct JPEG or PNG URL")
    if "availability" in r and r["availability"] not in AVAILABILITY:
        add("error", "availability", f'"{r["availability"]}" is not one of {sorted(AVAILABILITY)}; the row is rejected')

    price = parse_money(r["price"]) if "price" in r else None
    if "price" in r and (price is None or price[0] <= 0):
        add("error", "price", f'"{r["price"]}" must look like "79.99 USD": positive, no thousands separators, uppercase currency')
    if "sale_price" in r:
        sp = parse_money(r["sale_price"])
        if not sp or not price or sp[1] != price[1] or not (0 < sp[0] < price[0]):
            add("dropped", "sale_price", "must be above zero, below price, same currency; price is used instead")
    if "shipping_price" in r:
        sh = parse_money(r["shipping_price"])
        if not sh or (price and sh[1] != price[1]):
            add("dropped", "shipping_price", "must be money in the same currency as price")

    tc = as_list(r.get("target_countries"))
    if "target_countries" in r and (not tc or not all(isinstance(c, str) and COUNTRY.match(c) for c in tc)):
        add("error", "target_countries", 'must be uppercase two-letter country codes, e.g. ["US"]')

    if "gtin" in r and not gtin_ok(str(r["gtin"])):
        add("dropped", "gtin", f'"{r["gtin"]}" is not 8, 12, 13 or 14 digits with a valid check digit')
    if "mpn" in r and "brand" not in r:
        add("gap", "mpn", "submit mpn together with brand")

    for f, allowed in (("condition", CONDITION), ("gender", GENDER), ("age_group", AGE_GROUP)):
        if f in r and r[f] not in allowed:
            add("dropped", f, f'"{r[f]}" is not one of {sorted(allowed)}')

    for f in ("is_eligible_search", "is_eligible_checkout", "listing_has_variations",
              "accepts_returns", "accepts_exchanges", "is_digital", "is_ads_eligible"):
        if f in r and as_bool(r[f]) is None:
            add("dropped", f, "must be true or false")
    if as_bool(r.get("is_eligible_search")) is False:
        add("gap", "is_eligible_search", "search is off: this item will not appear in ChatGPT search or checkout")
    if as_bool(r.get("is_eligible_checkout")) and as_bool(r.get("is_eligible_search")) is False:
        add("dropped", "is_eligible_checkout", "checkout can't be on when search is off")
    if as_bool(r.get("is_eligible_checkout")) and as_bool(r.get("is_eligible_search")) is not False:
        for f in ("seller_privacy_policy", "seller_tos"):
            if not is_url(r.get(f)):
                add("error", f, "needed for checkout: an http(s) URL")

    # variants
    vd = r.get("variant_dict")
    if vd is not None:
        d = as_obj(vd)
        if not d or not all(str(k).strip() and str(v).strip() for k, v in d.items()):
            add("dropped", "variant_dict", "must be an object of non-empty option names and values")
        elif as_bool(r.get("listing_has_variations")) is not True or r.get("group_id") in (None, r.get("item_id")):
            add("dropped", "variant_dict", "ignored unless listing_has_variations is true and group_id differs from item_id")
    if "group_id" in r and r.get("group_id") == r.get("item_id"):
        add("dropped", "group_id", "must differ from item_id, or the row forms no group")
    if any(k.lower().startswith("custom_variant") for k in r) and vd is not None:
        add("error", "variant_dict", "don't mix legacy Custom_variant fields with variant_dict")

    # dimensions and weight
    dims = as_obj(r.get("dimensions")) if "dimensions" in r else None
    if "dimensions" in r:
        keys = set(dims or {}) - {"unit"}
        vals = [dims[k] for k in keys] if dims else []
        if (not dims or dims.get("unit") not in DIM_UNITS or len(keys & {"length", "width", "height"}) < 2
                or keys - {"length", "width", "height"} or not all(isinstance(v, str) and DECIMAL.match(v) and float(v) > 0 for v in vals)):
            add("dropped", "dimensions", "needs a unit (in, cm, ft, m, mm) and at least two of length, width, height as positive decimal strings")
    if "weight" in r and (r.get("item_weight_unit") not in WEIGHT_UNITS or not DECIMAL.match(str(r["weight"]))):
        add("dropped", "weight", "needs a positive decimal and item_weight_unit (g, kg, oz, lb)")

    # returns and reviews
    if "return_deadline_in_days" in r:
        ok = str(r["return_deadline_in_days"]).isdigit() and int(r["return_deadline_in_days"]) > 0
        if not ok or as_bool(r.get("accepts_returns")) is not True:
            add("dropped", "return_deadline_in_days", "a positive whole number of days, only with accepts_returns true")
    if "return_policy" in r and not is_url(r["return_policy"]):
        add("dropped", "return_policy", "must be an http(s) URL")
    if "star_rating" in r:
        s = str(r["star_rating"])
        rc = r.get("review_count")
        if not re.fullmatch(r"\d\.\d{2}", s) or not 0 <= float(s) <= 5:
            add("dropped", "star_rating", "a decimal from 0 to 5 with two decimals, e.g. 4.50")
        elif not (str(rc).isdigit() and int(rc) > 0):
            add("dropped", "star_rating", "pair it with a positive review_count")
    if "review_count" in r and not str(r["review_count"]).isdigit():
        add("dropped", "review_count", "a whole number, zero or more")
    if "additional_image_urls" in r:
        bad = [u for u in (as_list(r["additional_image_urls"]) or []) if not is_url(u)]
        if bad:
            add("dropped", "additional_image_urls", f"{len(bad)} invalid URL(s) will be dropped")
    return I
