"""Load a feed (JSONL, CSV or TSV), check every row, and summarise."""
from __future__ import annotations

import csv
import re
import json
from collections import Counter
from dataclasses import dataclass, field

from .answers import QUESTIONS, answerable
from .rules import Issue, check_row, normalise


@dataclass
class RowResult:
    n: int
    item_id: str
    title: str
    issues: list[Issue]
    answers: list[tuple[str, bool]]

    @property
    def rejected(self) -> bool:
        return any(i.level == "error" for i in self.issues)


@dataclass
class FeedResult:
    rows: list[RowResult] = field(default_factory=list)

    @property
    def accepted(self) -> int:
        return sum(not r.rejected for r in self.rows)

    def answer_rate(self) -> float:
        live = [r for r in self.rows if not r.rejected]
        if not live:
            return 0.0
        return sum(ok for r in live for _, ok in r.answers) / (len(live) * len(QUESTIONS))

    def by_question(self) -> list[tuple[str, float]]:
        live = [r for r in self.rows if not r.rejected]
        return [(q, sum(r.answers[i][1] for r in live) / len(live) if live else 0.0)
                for i, (q, _) in enumerate(QUESTIONS)]

    def top_fixes(self, k: int = 10) -> list[tuple[str, str, str, int]]:
        tidy = lambda m: re.sub(r"row \d+", "an earlier row", re.sub(r'^"[^"]*"\s*', "value ", m.split("; the row")[0]))
        c = Counter((i.level, i.field, tidy(i.message)) for r in self.rows for i in r.issues)
        order = {"error": 0, "dropped": 1, "gap": 2}
        return [(l, f, m, n) for (l, f, m), n in sorted(c.items(), key=lambda x: (order[x[0][0]], -x[1]))][:k]

    def score(self) -> int:
        """0-100: half for rows accepted, half for questions answerable on accepted rows."""
        if not self.rows:
            return 0
        return round(50 * self.accepted / len(self.rows) + 50 * self.answer_rate())


def read(path: str) -> list[dict]:
    if path.endswith((".jsonl", ".ndjson")):
        with open(path) as f:
            return [json.loads(line) for line in f if line.strip()]
    delim = "\t" if path.endswith(".tsv") else ","
    with open(path, newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def check(raw_rows: list[dict]) -> FeedResult:
    res = FeedResult()
    first, offers = {}, {}
    rows = [normalise(r) for r in raw_rows]
    for n, r in enumerate(rows, start=1):
        issues = check_row(r)
        iid = str(r.get("item_id")) if "item_id" in r else None
        if iid is not None:
            if iid in first:
                issues.append(Issue("error", "item_id", f"repeats the id on row {first[iid]}; ids must be unique"))
            else:
                first[iid] = n
        if "offer_id" in r:
            oid = str(r["offer_id"])
            if oid in offers:
                issues.append(Issue("dropped", "offer_id", f"repeats row {offers[oid]}; must be unique within the feed"))
            else:
                offers[oid] = n
        res.rows.append(RowResult(n, str(r.get("item_id", f"row {n}")), str(r.get("title", ""))[:80],
                                  issues, answerable(r, issues)))
    return res
