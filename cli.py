"""Fetch a URL and save it as Markdown.

HTML  -> Playwright renders the page, then DOM tree is scored with
         (category, keyword) weights to pick title + main content.
PDF   -> downloaded bytes are handed to marker-pdf (or pymupdf4llm fallback).

Run:
    python fetch/cli.py <url> [-o out.md] [--keywords a,b] \\
                       [--category-weights article=12,main=8]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from crawler import fetch
from extractor import extract_title_and_content, html_to_markdown
from pdf_convert import pdf_bytes_to_markdown


DEFAULT_CATEGORY_WEIGHTS: dict[str, float] = {
    "article": 10.0,
    "main": 8.0,
    "section": 4.0,
    "div": 1.0,
    "p": 1.5,
    "li": 0.8,
    "pre": 1.2,
    "blockquote": 1.2,
    "aside": 0.3,
    "nav": 0.05,
    "header": 0.2,
    "footer": 0.05,
    "form": 0.1,
    "a": 0.1,
    "button": 0.1,
    "label": 0.2,
}


def parse_kv_pairs(s: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        if not v:
            continue
        out[k.strip()] = float(v.strip())
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fetch",
        description="Fetch a URL (HTML or PDF) and emit Markdown.",
    )
    p.add_argument("url")
    p.add_argument(
        "-o", "--output", type=Path,
        help="Output .md path. Default: stdout.",
    )
    p.add_argument(
        "--keywords", default="",
        help="Comma-separated keywords; matching nodes get a score boost.",
    )
    p.add_argument(
        "--category-weights", default="",
        help="Override tag weights, e.g. article=12,main=8,div=0.5",
    )
    p.add_argument("--timeout", type=float, default=30.0,
                   help="Page load timeout in seconds (default 30).")
    p.add_argument(
        "--wait-until", default="domcontentloaded",
        choices=["load", "domcontentloaded", "networkidle"],
        help="Playwright wait condition (default: domcontentloaded, fast).",
    )
    p.add_argument(
        "--hq-pdf", action="store_true",
        help="Use marker-pdf for higher-quality PDF -> Markdown (slower).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    weights = {**DEFAULT_CATEGORY_WEIGHTS, **parse_kv_pairs(args.category_weights)}

    body, content_type = fetch(
        args.url, timeout=args.timeout, wait_until=args.wait_until,
    )

    is_pdf = "application/pdf" in content_type or args.url.lower().split("?")[0].endswith(".pdf")
    if is_pdf:
        md = pdf_bytes_to_markdown(body, hq=args.hq_pdf)
    else:
        html = body.decode("utf-8", errors="replace")
        title, content_html = extract_title_and_content(
            html, keywords=keywords, category_weights=weights,
        )
        md_body = html_to_markdown(content_html)
        md = f"# {title}\n\n{md_body}".strip() + "\n"

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
