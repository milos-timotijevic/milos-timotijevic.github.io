#!/usr/bin/env python3
"""Regression checks for the bilingual homepage.

The checks are intentionally insensitive to HTML attribute order so that
semantically equivalent serialization (for example by BeautifulSoup) does not
cause false failures.
"""

from __future__ import annotations

import argparse
import re
import sys
from html import unescape
from pathlib import Path


REQUIRED_IDS = {
    "top",
    "entry-points",
    "biografija",
    "biography",
    "profiles",
    "authority-identifiers",
    "official-profile",
    "awards",
    "selected-works",
    "bibliografija",
    "public-activity",
    "digital-infrastructure",
    "kontakt",
    "site-search",
}

# Navigation contract revised on 2026-12-01: one directory of six routes.
ROUTES = {
    "bibliography": ("Библиографија Bibliography", ("/bibliography/", "#selected-works")),
    "museum": ("Музејски и стручни рад Museum and Professional Work", ("#museum-work", "/exhibitions/", "/professional-service/")),
    "public": ("Јавни рад Public Activity", ("/public-activity/", "#public-activity")),
    "research": ("Истраживачке теме Research Themes", ("#research-framework",)),
    "data": ("Граф знања и отворени подаци Knowledge Graph and Open Data", ("#digital-infrastructure", "/knowledge-graph/", "/data/")),
    "profile": ("Биографија Biography", ("#biografija", "#profiles")),
}
RESEARCH_PATHS = {
    "/knowledge-graph/research/" + name + ".html"
    for name in (
        "local-modernity-symbolic-power", "cacak-local-modernity-case-study",
        "political-rituals-symbolic-politics", "national-ideology-intellectual-debates",
        "war-propaganda-memory", "culture-nationalism-symbolic-representation",
        "cultural-heritage-museums-public-history", "religious-life-social-practices",
    )
}
PUBLIC_PATHS = {"/public-activity/"} | {
    "/public-activity/" + name + "/" for name in (
        "newspaper-articles", "serials", "interviews", "online-articles",
        "tv-radio-podcast", "public-appearances",
    )
}
SELECTED_PATHS = {"/" + name + "/" for name in (
    "books", "catalogues", "book-chapters", "conference-papers", "articles", "book-reviews",
)}


def visible_text(fragment: str) -> str:
    fragment = re.sub(r"<script\b.*?</script>", " ", fragment, flags=re.I | re.S)
    fragment = re.sub(r"<style\b.*?</style>", " ", fragment, flags=re.I | re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return " ".join(unescape(fragment).split())


def tag_has_attr(source: str, tag: str, attr: str, value_pattern: str) -> bool:
    """Match an HTML tag attribute regardless of attribute order."""
    pattern = (
        rf"<{tag}\b"
        rf"(?=[^>]*\b{re.escape(attr)}=[\"']{value_pattern}[\"'])"
        rf"[^>]*>"
    )
    return re.search(pattern, source, re.I | re.S) is not None


def tag_has_attrs(source: str, tag: str, attrs: list[tuple[str, str]]) -> bool:
    lookaheads = "".join(
        rf"(?=[^>]*\b{re.escape(name)}=[\"']{value}[\"'])"
        for name, value in attrs
    )
    return re.search(rf"<{tag}\b{lookaheads}[^>]*>", source, re.I | re.S) is not None


def section_by_id(source: str, section_id: str) -> str:
    """Return one <section id=...> block regardless of attribute order."""
    start_match = re.search(
        rf"<section\b(?=[^>]*\bid=[\"']{re.escape(section_id)}[\"'])[^>]*>",
        source,
        re.I | re.S,
    )
    if not start_match:
        return ""

    # Homepage sections are not nested inside each other, so the next section
    # start safely marks the end of the current one for these regression checks.
    next_match = re.search(r"<section\b", source[start_match.end():], re.I)
    if not next_match:
        return source[start_match.start():]

    end = start_match.end() + next_match.start()
    return source[start_match.start():end]


def block_by_class(source: str, tag: str, class_name: str) -> str:
    start_match = re.search(
        rf"<{tag}\b(?=[^>]*\bclass=[\"'][^\"']*\b{re.escape(class_name)}\b[^\"']*[\"'])[^>]*>",
        source,
        re.I | re.S,
    )
    if not start_match:
        return ""

    close = re.search(rf"</{tag}>", source[start_match.end():], re.I)
    if not close:
        return source[start_match.start():]
    end = start_match.end() + close.end()
    return source[start_match.start():end]


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "index.html"
    if not path.exists():
        return ["index.html is missing"]

    source = path.read_text(encoding="utf-8")

    if not re.search(r"<meta\s+charset=[\"']?utf-8", source, re.I):
        errors.append("missing UTF-8 charset declaration")

    if not tag_has_attrs(
        source,
        "meta",
        [
            ("name", r"viewport"),
            ("content", r"[^\"']*width=device-width[^\"']*"),
        ],
    ):
        errors.append("missing mobile viewport metadata")

    if not tag_has_attrs(
        source,
        "meta",
        [
            ("name", r"description"),
            ("content", r"[^\"']+"),
        ],
    ):
        errors.append("missing non-empty meta description")

    if not tag_has_attrs(
        source,
        "link",
        [
            ("rel", r"canonical"),
            ("href", r"https://milos-timotijevic\.github\.io/"),
        ],
    ):
        errors.append("homepage canonical URL is missing or incorrect")

    if len(re.findall(r"<h1\b", source, re.I)) != 1:
        errors.append("homepage must contain exactly one h1")

    ids = re.findall(r"\bid=[\"']([^\"']+)[\"']", source, re.I)
    missing_ids = sorted(REQUIRED_IDS - set(ids))
    if missing_ids:
        errors.append("missing required ids: " + ", ".join(missing_ids))

    duplicates = sorted({value for value in ids if ids.count(value) > 1})
    if duplicates:
        errors.append("duplicate ids: " + ", ".join(duplicates))

    # Check actual destinations, not the obsolete separate museum/service card labels.
    nav = block_by_class(source, "nav", "main-nav")
    if not nav or len(re.findall(r'<nav\b[^>]*\bclass=["\'][^"\']*\bmain-nav\b', source, re.I)) != 1:
        errors.append("expected one main navigation block")
    if block_by_class(source, "nav", "quick-nav"):
        errors.append("duplicate quick navigation block")
    if nav and source.index(nav) > source.index('<main'):
        errors.append("main navigation must precede the main content")
    card_matches = re.findall(r'<div\b[^>]*\bdata-route=["\']([^"\']+)["\'][^>]*>(.*?)</div>', nav, re.I | re.S)
    if [key for key, _ in card_matches] != list(ROUTES):
        errors.append("navigation must contain the six ordered route cards")
    for key, body in card_matches:
        if key not in ROUTES:
            continue
        label, hrefs = ROUTES[key]
        if label not in visible_text(body):
            errors.append(f"missing bilingual route label: {label}")
        for href in hrefs:
            if not tag_has_attr(body, "a", "href", re.escape(href)):
                errors.append(f"missing route link {key}: {href}")
    if not section_by_id(source, "entry-points"):
        errors.append("cannot locate research interests section")
    for section_id, hrefs in (("research-framework", RESEARCH_PATHS), ("public-activity", PUBLIC_PATHS), ("selected-works", SELECTED_PATHS)):
        section = section_by_id(source, section_id)
        if not section:
            errors.append(f"missing section: {section_id}")
        for href in sorted(hrefs):
            if not tag_has_attr(section, "a", "href", re.escape(href)):
                errors.append(f"missing link in {section_id}: {href}")
    for label in ("bibliografija", "selected-works", "museum-work", "public-activity", "digital-infrastructure", "harvard-dataverse-release", "research-framework"):
        if label not in ids:
            errors.append(f"missing section anchor: {label}")
    if section_by_id(source, "bibliografija") and section_by_id(source, "selected-works"):
        if source.index(section_by_id(source, "bibliografija")) > source.index(section_by_id(source, "selected-works")):
            errors.append("bibliography must precede selected works")
    if re.search(r"\b\d+\s+(?:библиографских\s+јединица|јединица|bibliographic\s+entries|entries)\b", visible_text(section_by_id(source, "bibliografija")), re.I):
        errors.append("avoid a mutable bibliography total on the homepage")

    footer_match = re.search(r"<footer\b[^>]*>(.*?)</footer>", source, re.I | re.S)
    footer = visible_text(footer_match.group(1)) if footer_match else ""
    if "Последње ажурирање / Last updated:" not in footer:
        errors.append("visible bilingual last-updated text is missing from footer")

    if footer_match and re.search(
        r"<a\b[^>]*>[^<]*(?:Последње ажурирање|Last updated)",
        footer_match.group(1),
        re.I,
    ):
        errors.append("last-updated value must be visible text, not a link")

    if not re.search(r"@media\s*\(max-width\s*:\s*\d+px\)", source, re.I):
        errors.append("missing responsive mobile CSS media query")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    args = parser.parse_args()

    errors = validate(Path(args.root).resolve())
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        print(f"Homepage contract: FAIL ({len(errors)} error(s))")
        return 1

    print("Homepage contract: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
