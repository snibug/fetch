"""Pick the main content block from an HTML page and render it as Markdown.

The DOM is turned into a *segment tree*: every element is a segment whose
score is the content weight of its subtree (tag-category weight applied to the
text each element directly contributes, plus keyword bonuses). Selection then
walks the tree deciding, at each node, whether to **merge** its children — i.e.
treat this node as the content segment — or to **descend** into a single
dominant child. A node is merged when its content is spread across several
children (a cohesive block); we descend when one child holds most of the
content (the node is just chrome wrapped around it).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from bs4 import BeautifulSoup, NavigableString, Tag
from markdownify import markdownify as _md

_DROP_TAGS = ("script", "style", "noscript", "template", "svg")

# A child is treated as "dominant" (so we descend instead of merging) when it
# holds at least this fraction of its parent segment's score.
_DOMINANCE = 0.65
# Don't descend into segments smaller than this (avoid drilling into snippets).
_MIN_TEXT = 80


@dataclass
class Segment:
    node: Tag
    score: float
    text_len: int
    children: list["Segment"] = field(default_factory=list)


def _title(soup: BeautifulSoup) -> str:
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        return og["content"].strip()
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(" ", strip=True)
    return "Untitled"


def _direct_text_len(node: Tag) -> int:
    """Length of text directly under `node`, not inside child elements."""
    return sum(
        len(c.strip())
        for c in node.children
        if isinstance(c, NavigableString)
    )


def _build(node: Tag, weights: dict[str, float], keywords: list[str]) -> Segment:
    """Post-order: score = own weighted text + keyword bonus + children scores."""
    tag_weight = weights.get(node.name, 1.0)
    direct = _direct_text_len(node)

    own = tag_weight * direct
    if keywords and direct:
        low = node.get_text(" ", strip=True).lower()
        # only count occurrences attributable to this node's direct text region
        own += sum(low.count(k.lower()) for k in keywords) * 200.0

    children = [
        _build(c, weights, keywords)
        for c in node.children
        if isinstance(c, Tag) and c.name not in _DROP_TAGS
    ]
    score = own + sum(c.score for c in children)
    text_len = direct + sum(c.text_len for c in children)
    return Segment(node, score, text_len, children)


def _select(seg: Segment) -> Segment:
    """Merge children (return seg) or descend into a dominant child."""
    if not seg.children or seg.text_len < _MIN_TEXT:
        return seg
    best = max(seg.children, key=lambda s: s.score)
    if best.score > 0 and best.score >= _DOMINANCE * seg.score:
        return _select(best)  # one child dominates -> drill in, don't merge
    return seg  # content spread across children -> this node is the segment


def extract_title_and_content(
    html: str,
    keywords: list[str] | None = None,
    category_weights: dict[str, float] | None = None,
) -> tuple[str, str]:
    keywords = keywords or []
    weights = category_weights or {}
    soup = BeautifulSoup(html, "lxml")

    title = _title(soup)
    for tag in soup(_DROP_TAGS):
        tag.decompose()

    root = soup.body or soup
    if not isinstance(root, Tag):
        return title, str(soup)

    tree = _build(root, weights, keywords)
    chosen = _select(tree)
    return title, str(chosen.node)


def html_to_markdown(content_html: str) -> str:
    return _md(content_html, heading_style="ATX", strip=["a"]).strip()
