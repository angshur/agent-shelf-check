# agent-shelf-check

**What will a shopping agent see when it reads your product feed?**

Buyers are starting to ask ChatGPT what to buy, and the agent answers from the merchant's product feed. A feed that passed for search ads can still fail here: a price written `$49.99`, availability written `In Stock`, a placeholder `n/a`, a sale price above the list price. Some of those reject the row outright. Others are silently dropped, and the agent has to tell the buyer "I don't know" about shipping, returns or reviews.

`agent-shelf-check` reads a feed (JSONL, CSV or TSV) and reports:

- **Readiness, 0 to 100:** half for rows accepted, half for buyer questions answerable.
- **Fix these first:** every problem, grouped and ranked: *error* (row rejected), *dropped* (value ignored), *gap* (allowed, but the agent loses an answer).
- **Ten buyer questions** (in stock? what will shipping cost? can I return it? is it any good? will it fit? is it the same product as elsewhere? can I buy it here?) and the share of your catalogue that can answer each.
- **Every row**, with what the agent can't answer about it.

![report](docs/report.png)

## Try it (Python 3.10+, no dependencies)

```bash
python -m shelf demo                       # sample outdoor-gear feed with realistic mistakes
python -m shelf my-feed.jsonl --out report # your feed; report/index.html
python -m shelf my-feed.csv --fail-under 80   # use in CI: exit 1 below 80
python -m unittest discover -s tests -t .
```

## What it checks

Written from OpenAI's public product feed schema for commerce in ChatGPT (developers.openai.com/commerce/specs/feed), read on 2026-12-22. Among the rules:

- the ten required fields, including `seller_name` and `target_countries`; placeholders like `null` or `n/a` are rejected
- `availability` limited to `in_stock`, `out_of_stock`, `pre_order`, `backorder`, `unknown`
- money as `"79.99 USD"`: decimal point, no thousands separators, two decimals for USD; `sale_price` strictly below `price`, same currency
- GTINs of 8, 12, 13 or 14 digits with a valid check digit
- variants: `variant_dict` only counts with `listing_has_variations` true and a `group_id` different from `item_id`
- checkout: only when search is on, with `seller_privacy_policy` and `seller_tos` URLs
- returns, reviews, dimensions and weight rules; the spec's field aliases (`id`, `sku`, `enable_search`...), with the primary name winning

## What it won't do

- It isn't affiliated with OpenAI and doesn't submit anything. The spec page carries no version number: re-check it before relying on a rule.
- It doesn't fetch your URLs or images; it checks their form, not whether they load.
- Merchant eligibility and prohibited products are decided by OpenAI's onboarding, not by the feed.

Built by Angshuman Rudra. MIT licence.
