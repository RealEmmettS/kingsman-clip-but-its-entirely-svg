"""Observe page state from Playwright without adding eval permission to the site."""
from time import monotonic


def until(page, expression, *, arg=None, timeout=30000, polling=75):
    limit = monotonic() + timeout / 1000
    while True:
        value = page.evaluate(expression, arg)
        if value:
            return
        if monotonic() >= limit:
            raise AssertionError(f'Browser condition did not become true in {timeout} ms: {expression[:140]}')
        page.wait_for_timeout(polling)
