"""Day 17 | Reserve slot, date unassigned | Offline strategy entry point."""


def target(closes: tuple[float, ...], news: tuple[dict[str, str], ...]) -> int:
    """Choose -1, 0 or 1 for the next bar using past closes and newly tradable news."""
    return 0
