import os
import tempfile
import unittest

from shelf.feed import check, read
from shelf.rules import check_row, gtin_ok, normalise, parse_money

GOOD = {"item_id": "A1", "title": "Tent", "description": "A tent.", "url": "https://x.com/p/a1",
        "brand": "Northpine", "seller_name": "Shop", "image_url": "https://x.com/a1.jpg",
        "availability": "in_stock", "price": "79.99 USD", "target_countries": ["US"]}


def levels(row):
    return {(i.level, i.field) for i in check_row(normalise(row))}


class Rules(unittest.TestCase):
    def test_clean_row(self):
        self.assertEqual(levels(GOOD), set())

    def test_each_required_field(self):
        for f in GOOD:
            row = {k: v for k, v in GOOD.items() if k != f}
            self.assertIn(("error", f), levels(row), f)

    def test_gtin_check_digit(self):
        for g in ("4006381333931", "036000291452", "96385074", "00012345600012"):
            self.assertTrue(gtin_ok(g), g)
        for g in ("4006381333932", "12345", "0360002914521x", "978-0-306-40615-7"):
            self.assertFalse(gtin_ok(g), g)

    def test_money(self):
        self.assertEqual(parse_money("79.99 USD"), (79.99, "USD"))
        for bad in ("$79.99", "79.9 USD", "1,299.00 USD", "79.99 usd", "79.99USD"):
            self.assertIsNone(parse_money(bad), bad)

    def test_availability_enum(self):
        self.assertIn(("error", "availability"), levels({**GOOD, "availability": "In Stock"}))
        self.assertEqual(levels({**GOOD, "availability": "unknown"}), set())

    def test_placeholder(self):
        self.assertIn(("error", "brand"), levels({**GOOD, "brand": "N/A"}))
        self.assertIn(("dropped", "color"), levels({**GOOD, "color": "null"}))

    def test_sale_price_must_be_lower(self):
        self.assertIn(("dropped", "sale_price"), levels({**GOOD, "sale_price": "89.99 USD"}))
        self.assertNotIn(("dropped", "sale_price"), levels({**GOOD, "sale_price": "59.99 USD"}))

    def test_aliases(self):
        r = normalise({**{k: v for k, v in GOOD.items() if k != "item_id"}, "sku": "S1", "enable_search": "true"})
        self.assertEqual(r["item_id"], "S1")
        self.assertEqual(r["is_eligible_search"], "true")
        r = normalise({**GOOD, "id": "OTHER"})
        self.assertEqual(r["item_id"], "A1")  # primary name wins

    def test_variants(self):
        v = {**GOOD, "group_id": "G", "variant_dict": {"size": "10"}}
        self.assertIn(("dropped", "variant_dict"), levels(v))
        self.assertNotIn(("dropped", "variant_dict"), levels({**v, "listing_has_variations": True}))
        self.assertIn(("dropped", "group_id"), levels({**GOOD, "group_id": "A1"}))

    def test_checkout_needs_policies_unless_search_off(self):
        c = {**GOOD, "is_eligible_checkout": True}
        self.assertIn(("error", "seller_tos"), levels(c))
        off = levels({**c, "is_eligible_search": False})
        self.assertIn(("dropped", "is_eligible_checkout"), off)
        self.assertNotIn(("error", "seller_tos"), off)

    def test_star_rating_needs_reviews(self):
        self.assertIn(("dropped", "star_rating"), levels({**GOOD, "star_rating": "4.50"}))
        self.assertNotIn(("dropped", "star_rating"), levels({**GOOD, "star_rating": "4.50", "review_count": 12}))

    def test_returns_window_needs_accepts_returns(self):
        self.assertIn(("dropped", "return_deadline_in_days"), levels({**GOOD, "return_deadline_in_days": 30}))
        self.assertNotIn(("dropped", "return_deadline_in_days"),
                         levels({**GOOD, "return_deadline_in_days": 30, "accepts_returns": True}))

    def test_dimensions(self):
        self.assertNotIn(("dropped", "dimensions"), levels({**GOOD, "dimensions": {"length": "10", "width": "5", "unit": "in"}}))
        self.assertIn(("dropped", "dimensions"), levels({**GOOD, "dimensions": {"length": "10", "unit": "in"}}))


class Feed(unittest.TestCase):
    def test_duplicate_only_rejects_repeat(self):
        res = check([GOOD, {**GOOD, "title": "again"}])
        self.assertFalse(res.rows[0].rejected)
        self.assertTrue(res.rows[1].rejected)

    def test_csv_and_jsonl_agree(self):
        d = tempfile.mkdtemp()
        csv_p = os.path.join(d, "f.csv")
        with open(csv_p, "w") as f:
            f.write(",".join(GOOD) + "\n")
            f.write(",".join('"[""US""]"' if k == "target_countries" else str(v) for k, v in GOOD.items()) + "\n")
        res = check(read(csv_p))
        self.assertEqual(res.accepted, 1)

    def test_sample_feed(self):
        p = os.path.join(os.path.dirname(__file__), "..", "examples", "sample-feed.jsonl")
        res = check(read(p))
        self.assertEqual(len(res.rows), 8)
        self.assertEqual(res.accepted, 3)
        self.assertTrue(0 < res.score() < 100)


if __name__ == "__main__":
    unittest.main()
