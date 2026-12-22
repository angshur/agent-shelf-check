"""What a shopping agent could tell a buyer from this row, and what it would have to say "I don't know" to.

The questions are the ones buyers ask an assistant before they buy. Each needs specific feed
fields to be present and valid; a field the rules drop counts as missing.
"""
from __future__ import annotations

from .rules import Issue, as_bool

QUESTIONS = [
    ("Is it in stock?", lambda r: r.get("availability") in ("in_stock", "out_of_stock", "pre_order", "backorder")),
    ("What does it cost?", lambda r: "price" in r),
    ("What will shipping cost?", lambda r: "shipping_price" in r or "shipping" in r or as_bool(r.get("is_digital")) is True),
    ("Can I return it, and for how long?", lambda r: as_bool(r.get("accepts_returns")) is False
        or (as_bool(r.get("accepts_returns")) is True and "return_deadline_in_days" in r)),
    ("Is it any good?", lambda r: "star_rating" in r and "review_count" in r),
    ("Will it fit / how big is it?", lambda r: "dimensions" in r or "size" in r or "weight" in r),
    ("What options does it come in?", lambda r: "variant_dict" in r or "color" in r or "size" in r),
    ("Is this the same product as elsewhere?", lambda r: "gtin" in r or ("mpn" in r and "brand" in r)),
    ("Is it new?", lambda r: "condition" in r),
    ("Can I buy it right here?", lambda r: as_bool(r.get("is_eligible_checkout")) is True),
]


def answerable(row: dict, issues: list[Issue]) -> list[tuple[str, bool]]:
    lost = {i.field for i in issues if i.level in ("dropped", "error")}
    usable = {k: v for k, v in row.items() if k not in lost}
    return [(q, bool(f(usable))) for q, f in QUESTIONS]
