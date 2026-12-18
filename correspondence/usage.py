"""Adapted accounting concepts from museum-transcription/token_usage.py.

No price table is copied. Missing counters stay unknown, including cached/reasoning.
"""
from collections import defaultdict
from math import fsum


def read_usage(response):
    source = (response or {}).get("usage_metadata") or {}
    def count(name):
        value = source.get(name)
        return value if type(value) is int and value >= 0 else None
    usage = {k: count(v) for k, v in dict(input="prompt_token_count", output="candidates_token_count",
             reasoning="thoughts_token_count", cached="cached_content_token_count",
             total="total_token_count").items()}
    usage["billed_output"] = (usage["output"] + usage["reasoning"]
                              if usage["output"] is not None and usage["reasoning"] is not None else None)
    return usage


def estimate(usage, model, rates):
    if not rates or rates["model"] != model or any(usage[k] is None for k in ("input", "cached", "billed_output")):
        return None
    if usage["cached"] > usage["input"]:
        return None
    return dict(amount=((usage["input"] - usage["cached"]) * rates["input"] +
                        usage["cached"] * rates["cached"] + usage["billed_output"] * rates["output"]) / 1_000_000,
                currency=rates["currency"], assumptions=rates, kind="estimate, not invoice")


def summarize_usage(attempts):
    """Return complete totals and reported subtotals with coverage for each field."""
    totals, reported = {}, {}
    for field in ("input", "output", "reasoning", "cached", "total"):
        counts = [count for attempt in attempts
                  if (count := (attempt.get("usage") or {}).get(field)) is not None]
        subtotal = sum(counts)
        totals[field] = subtotal if len(counts) == len(attempts) else None
        reported[field] = dict(tokens=subtotal if counts else None, attempts=len(counts))
    return totals, reported


def aggregate(attempts):
    return summarize_usage(attempts)[0]


def summarize_costs(attempts):
    by_currency = defaultdict(list)
    for attempt in attempts:
        cost = attempt.get("cost")
        if cost is not None:
            by_currency[cost["currency"]].append(cost["amount"])
    return dict(attempts=sum(len(amounts) for amounts in by_currency.values()),
                by_currency={currency: fsum(amounts) for currency, amounts in by_currency.items()})
