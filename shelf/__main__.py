"""python -m shelf FEED [--out report]   check a JSONL, CSV or TSV product feed
python -m shelf demo                    run on the sample feed in examples/"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .feed import check, read
from .report import to_html


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="shelf", description="Check a product feed against OpenAI's commerce feed schema.")
    ap.add_argument("feed", help="path to .jsonl/.csv/.tsv, or 'demo'")
    ap.add_argument("--out", default="report")
    ap.add_argument("--fail-under", type=int, default=0, help="exit 1 if readiness is below this (for CI)")
    a = ap.parse_args(argv)
    path = os.path.join(os.path.dirname(__file__), "..", "examples", "sample-feed.jsonl") if a.feed == "demo" else a.feed
    try:
        res = check(read(path))
    except (OSError, ValueError) as e:
        print("Error:", e, file=sys.stderr)
        return 1
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "index.html"), "w") as f:
        f.write(to_html(res, os.path.basename(path)))
    print(json.dumps({"readiness": res.score(), "rows": len(res.rows), "accepted": res.accepted,
                      "answerable_pct": round(100 * res.answer_rate()),
                      "top_fixes": [f"{l} {fl}: {m} ({n})" for l, fl, m, n in res.top_fixes(5)]}, indent=2))
    print("Report:", os.path.join(a.out, "index.html"))
    return 1 if res.score() < a.fail_under else 0


if __name__ == "__main__":
    sys.exit(main())
