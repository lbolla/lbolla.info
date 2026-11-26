#!/usr/bin/env python3
"""Create a Hugo book or article post in content/reading/ with populated frontmatter."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[4]
CONTENT_READING_DIR = REPO_ROOT / "content" / "reading"
USER_AGENT = "lbolla.info-reading-post-helper/1.0"


def slugify(text: str) -> str:
    """Convert a title into a lowercase kebab-case filename slug."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or "untitled"


def fetch_json(url: str, timeout: int = 10) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_html_head(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(131072)  # Read up to 128 KB for <head> metadata
        return raw.decode("utf-8", errors="replace")


def lookup_book_openlibrary(title: str, author: str | None = None) -> dict[str, str]:
    """Query Open Library search API for book metadata and cover URL."""
    params = {"title": title, "limit": "5"}
    if author:
        params["author"] = author
    url = f"https://openlibrary.org/search.json?{urllib.parse.urlencode(params)}"
    data = fetch_json(url)
    docs = data.get("docs") or []
    if not docs:
        return {}

    # Prefer a doc that has a cover_i and first_publish_year
    best = next(
        (d for d in docs if d.get("cover_i") and d.get("first_publish_year")),
        docs[0],
    )

    result: dict[str, str] = {}
    if best.get("title"):
        result["title"] = str(best["title"])
    authors = best.get("author_name") or []
    if authors:
        result["author"] = str(authors[0])
    if best.get("first_publish_year"):
        result["publication-date"] = str(best["first_publish_year"])
    if best.get("cover_i"):
        result["image"] = f"https://covers.openlibrary.org/b/id/{best['cover_i']}-L.jpg"
    if best.get("key"):
        result["external_url"] = f"https://openlibrary.org{best['key']}"
    return result


def extract_meta_tag(head_html: str, names: list[str]) -> str:
    """Extract content from <meta name=... or property=...> tags."""
    for name in names:
        pattern = re.compile(
            rf'<meta[^>]+(?:name|property)=["\']{re.escape(name)}["\'][^>]+content=["\']([^"\']+)["\']',
            re.IGNORECASE,
        )
        m = pattern.search(head_html)
        if m:
            return html.unescape(m.group(1).strip())
        pattern_rev = re.compile(
            rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:name|property)=["\']{re.escape(name)}["\']',
            re.IGNORECASE,
        )
        m = pattern_rev.search(head_html)
        if m:
            return html.unescape(m.group(1).strip())
    return ""


def lookup_article_url(url: str) -> dict[str, str]:
    """Extract basic article metadata from HTML <head>."""
    head_html = fetch_html_head(url)
    result: dict[str, str] = {"external_url": url}

    title = extract_meta_tag(head_html, ["og:title", "twitter:title", "citation_title"])
    if not title:
        m = re.search(r"<title[^>]*>(.*?)</title>", head_html, re.IGNORECASE | re.DOTALL)
        if m:
            title = html.unescape(re.sub(r"\s+", " ", m.group(1)).strip())
    if title:
        result["title"] = title

    author = extract_meta_tag(
        head_html, ["author", "article:author", "citation_author", "parsely-author"]
    )
    if author:
        result["author"] = author

    pub_date = extract_meta_tag(
        head_html,
        [
            "article:published_time",
            "datePublished",
            "pubdate",
            "date",
            "citation_publication_date",
        ],
    )
    year_match = re.search(r"\b(19|20)\d{2}\b", pub_date)
    if year_match:
        result["publication-date"] = year_match.group(0)

    return result


def split_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Split YAML frontmatter and markdown body."""
    if not content.startswith("---\n"):
        raise ValueError("Expected YAML frontmatter starting with '---'")
    end = content.find("\n---\n", 4)
    if end == -1:
        raise ValueError("Expected closing '---' for YAML frontmatter")
    fm_text = content[4:end]
    body = content[end + 5 :]
    data = yaml.safe_load(fm_text) or {}
    return data, body


def format_frontmatter(data: dict[str, Any]) -> str:
    """Serialize frontmatter preserving readable YAML style."""
    dumped = yaml.safe_dump(
        data,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )
    return f"---\n{dumped}---\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a Hugo book or article post in content/reading/."
    )
    parser.add_argument("kind", choices=["book", "article"], help="Post kind")
    parser.add_argument("--title", required=True, help="Book or article title")
    parser.add_argument("--slug", help="Optional filename slug (without .md)")
    parser.add_argument("--author", help="Author name")
    parser.add_argument("--year", dest="publication_date", help="Publication year")
    parser.add_argument("--image", help="Cover image URL (for books)")
    parser.add_argument("--external-url", help="External URL for the book or article")
    parser.add_argument("--rating", help="Rating (e.g. 1-5)")
    parser.add_argument(
        "--tag",
        action="append",
        dest="extra_tags",
        default=[],
        help="Additional tag(s) beyond book/article (can be repeated)",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Set draft: false instead of draft: true",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Auto-fetch missing metadata (Open Library for books, URL <head> for articles)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite if the target file already exists",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be written without creating files",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    fetched: dict[str, str] = {}
    if args.auto:
        try:
            if args.kind == "book":
                fetched = lookup_book_openlibrary(args.title, args.author)
            elif args.kind == "article" and args.external_url:
                fetched = lookup_article_url(args.external_url)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            print(f"Warning: auto-lookup failed: {exc}", file=sys.stderr)

    title = args.title or fetched.get("title", "")
    slug = args.slug or slugify(title)
    rel_path = f"reading/{slug}.md"
    target_path = CONTENT_READING_DIR / f"{slug}.md"

    if target_path.exists() and not args.force and not args.dry_run:
        print(f"Error: {target_path} already exists (use --force to overwrite)", file=sys.stderr)
        return 1

    if args.dry_run:
        archetype_path = REPO_ROOT / "archetypes" / f"{args.kind}.md"
        raw_template = archetype_path.read_text(encoding="utf-8")
        # Preview with placeholder date
        fm = {
            "title": title,
            "date": "AUTO_HUGO_DATE",
            "draft": not args.publish,
            "tags": [args.kind, *[t for t in args.extra_tags if t != args.kind]],
            "author": args.author or fetched.get("author", ""),
            "publication-date": args.publication_date or fetched.get("publication-date", ""),
            "rating": args.rating or "",
        }
        if args.kind == "book":
            fm["image"] = args.image or fetched.get("image", "")
        fm["external_url"] = args.external_url or fetched.get("external_url", "")
        end = raw_template.find("\n---\n", 4)
        body = raw_template[end + 5 :] if end != -1 else ""
        print(f"[dry-run] Target: {target_path}")
        print(format_frontmatter(fm) + body)
        return 0

    if target_path.exists() and args.force:
        target_path.unlink()

    subprocess.run(
        ["hugo", "new", "--kind", args.kind, rel_path],
        cwd=REPO_ROOT,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    content = target_path.read_text(encoding="utf-8")
    fm, body = split_frontmatter(content)

    tags = [args.kind]
    for tag in args.extra_tags:
        if tag not in tags:
            tags.append(tag)

    fm["title"] = title
    fm["draft"] = not args.publish
    fm["tags"] = tags
    fm["author"] = args.author if args.author is not None else fetched.get("author", fm.get("author", ""))
    fm["publication-date"] = (
        args.publication_date
        if args.publication_date is not None
        else fetched.get("publication-date", fm.get("publication-date", ""))
    )
    fm["rating"] = args.rating if args.rating is not None else fm.get("rating", "")
    if args.kind == "book":
        fm["image"] = args.image if args.image is not None else fetched.get("image", fm.get("image", ""))
    fm["external_url"] = (
        args.external_url
        if args.external_url is not None
        else fetched.get("external_url", fm.get("external_url", ""))
    )

    target_path.write_text(format_frontmatter(fm) + body, encoding="utf-8")
    print(f"Created: {target_path}")
    print(format_frontmatter(fm).rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
