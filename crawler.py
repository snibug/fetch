"""Fetch raw bytes for a URL.

HTML pages are rendered with Playwright (Chromium) so JS-driven content is
captured. PDFs are downloaded directly. Returns (body_bytes, content_type).
"""
from __future__ import annotations

import urllib.request

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _download(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch(
    url: str,
    timeout: float = 30.0,
    wait_until: str = "domcontentloaded",
) -> tuple[bytes, str]:
    if url.lower().split("?")[0].endswith(".pdf"):
        return _download(url, timeout), "application/pdf"

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(user_agent=UA)
            page = ctx.new_page()
            resp = page.goto(
                url, timeout=int(timeout * 1000), wait_until=wait_until,
            )
            ctype = resp.headers.get("content-type", "") if resp else ""
            if "application/pdf" in ctype and resp is not None:
                return resp.body(), ctype
            return page.content().encode("utf-8"), ctype or "text/html"
        finally:
            browser.close()
