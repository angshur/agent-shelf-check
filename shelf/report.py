"""One-page HTML report."""
from __future__ import annotations

import html

from .feed import FeedResult

E = html.escape
CSS = """body{margin:0;background:#E6EBE3;color:#121513;font:15px/1.55 -apple-system,"Segoe UI",sans-serif}
.w{max-width:1000px;margin:0 auto;padding:32px 20px 48px}h1{font:800 42px/1 "Arial Narrow",sans-serif;text-transform:uppercase;margin:6px 0}
.lab{font:600 12px ui-monospace,Menlo,monospace;text-transform:uppercase;letter-spacing:.06em;color:#7A847C}
.panel{background:#131614;color:#EEF1EA;border-radius:8px;padding:22px;margin:20px 0}
.nums{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.nums b{display:block;font:800 30px/1 "Arial Narrow",sans-serif}.nums span{font-size:12.5px;color:#9EA89F}
.card{background:#fff;border:1px solid #C9D2C3;border-radius:8px;padding:18px;margin:16px 0;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13.5px}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid #F2F5EF;vertical-align:top}
.error{color:#A33B2A;font-weight:700}.dropped{color:#8A5F12;font-weight:700}.gap{color:#3D5F7A;font-weight:700}
.bar{background:#F2F5EF;border-radius:3px;height:10px;width:160px;display:inline-block;vertical-align:middle}.bar i{display:block;height:10px;border-radius:3px;background:#2F5D46}
.y{color:#2F6B4A}.n{color:#A33B2A}@media(max-width:640px){.nums{grid-template-columns:1fr 1fr}}"""


def to_html(res: FeedResult, name: str) -> str:
    n = len(res.rows)
    nums = [(str(res.score()), "readiness, out of 100"), (f"{res.accepted}/{n}", "rows accepted"),
            (f"{100 * res.answer_rate():.0f}%", "buyer questions answerable"),
            (str(sum(len(r.issues) for r in res.rows)), "issues")]
    fixes = "".join(f'<tr><td class="{l}">{l}</td><td><code>{E(f)}</code></td><td>{E(m)}</td><td>{c}</td></tr>'
                    for l, f, m, c in res.top_fixes())
    qs = "".join(f'<tr><td>{E(q)}</td><td><span class="bar"><i style="width:{100 * p:.0f}%"></i></span> {100 * p:.0f}%</td></tr>'
                 for q, p in res.by_question())
    rows = ""
    for r in res.rows:
        iss = "<br>".join(f'<span class="{i.level}">{i.level}</span> <code>{E(i.field)}</code> {E(i.message)}' for i in r.issues) or "clean"
        miss = ", ".join(E(q) for q, ok in r.answers if not ok) or "none"
        rows += f"<tr><td>{r.n}</td><td><b>{E(r.item_id)}</b><br>{E(r.title)}</td><td>{'<span class=error>rejected</span>' if r.rejected else '<span class=y>accepted</span>'}</td><td>{iss}</td><td>{miss}</td></tr>"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent shelf check: {E(name)}</title><style>{CSS}</style></head><body><div class="w">
<div class="lab">Agent shelf check</div><h1>What the shopping agent sees</h1><p>Feed: <code>{E(name)}</code>, checked against OpenAI's commerce product feed schema (public spec, read 2026-12-22). Independent tool, not affiliated with OpenAI.</p>
<div class="panel"><div class="nums">{''.join(f'<div><b>{E(a)}</b><span>{E(b)}</span></div>' for a, b in nums)}</div></div>
<div class="card"><div class="lab">Fix these first</div><table><tr><th>Level</th><th>Field</th><th>Problem</th><th>Rows</th></tr>{fixes}</table>
<p class="lab">error: row rejected · dropped: value ignored · gap: allowed, but the agent loses an answer</p></div>
<div class="card"><div class="lab">Questions a buyer asks, answerable from accepted rows</div><table>{qs}</table></div>
<div class="card"><div class="lab">Every row</div><table><tr><th>#</th><th>Item</th><th>Status</th><th>Issues</th><th>The agent can't answer</th></tr>{rows}</table></div>
</div></body></html>"""
