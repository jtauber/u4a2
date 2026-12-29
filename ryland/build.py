#!/usr/bin/env python3
"""
Build script for U4A2 Ryland site.
Converts Jekyll-style site to static HTML using Ryland library.
"""

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

import yaml
from markdown import Markdown
from markdown.extensions.fenced_code import FencedCodeExtension
from markdown.extensions.tables import TableExtension
from markdown.extensions.toc import TocExtension
from ryland import Ryland

# Configuration
SOURCE_DIR = Path("~/Development/Games/u4a2").expanduser()
OUTPUT_DIR = Path("output")
TEMPLATE_DIR = Path("templates")
PANTRY_DIR = Path("pantry")

# Site metadata
SITE_TITLE = "U4A2"
SITE_SUBTITLE = "Ultima IV for Apple ]["


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from markdown content."""
    if content.startswith("---\n"):
        parts = content.split("---\n", 2)
        if len(parts) >= 3:
            frontmatter = yaml.safe_load(parts[1]) or {}
            body = parts[2]
            return frontmatter, body
    return {}, content


def extract_title(body: str) -> str | None:
    """Extract title from first H1 heading."""
    for line in body.split("\n"):
        if line.startswith("# "):
            return line[2:].strip()
    return None


def scan_pages() -> list[dict[str, Any]]:
    """Scan all markdown files and extract page data."""
    pages = []

    # Scan root pages
    for md_file in SOURCE_DIR.glob("*.md"):
        if md_file.name == "README.md":
            continue
        content = md_file.read_text()
        frontmatter, body = parse_frontmatter(content)
        # Extract title from frontmatter or first H1
        title = frontmatter.get("title") or extract_title(body) or md_file.stem
        pages.append({
            "file": md_file,
            "url": "" if md_file.name == "index.md" else md_file.stem,
            "title": title,
            "frontmatter": frontmatter,
            "body": body,
        })

    # Scan disk directories
    for disk_num in range(1, 5):
        disk_dir = SOURCE_DIR / f"DISK_{disk_num:02d}"
        if not disk_dir.exists():
            continue

        # Process disk index
        disk_index = disk_dir / "index.md"
        if disk_index.exists():
            content = disk_index.read_text()
            frontmatter, body = parse_frontmatter(content)
            title = frontmatter.get("title") or extract_title(body) or f"DISK {disk_num}"
            pages.append({
                "file": disk_index,
                "url": f"DISK_{disk_num:02d}",
                "title": title,
                "frontmatter": frontmatter,
                "body": body,
            })

        # Process subdirectories
        for subdir in sorted(disk_dir.iterdir()):
            if not subdir.is_dir():
                continue

            # Subdirectory index
            sub_index = subdir / "index.md"
            if sub_index.exists():
                content = sub_index.read_text()
                frontmatter, body = parse_frontmatter(content)
                title = frontmatter.get("title") or extract_title(body) or subdir.name
                pages.append({
                    "file": sub_index,
                    "url": f"DISK_{disk_num:02d}/{subdir.name}",
                    "title": title,
                    "frontmatter": frontmatter,
                    "body": body,
                })

            # Nested pages (full_listing.md and any subroutine pages)
            for nested in sorted(subdir.glob("*.md")):
                if nested.name == "index.md":
                    continue
                content = nested.read_text()
                frontmatter, body = parse_frontmatter(content)
                title = frontmatter.get("title") or extract_title(body) or nested.stem
                pages.append({
                    "file": nested,
                    "url": f"DISK_{disk_num:02d}/{subdir.name}/{nested.stem}",
                    "title": title,
                    "frontmatter": frontmatter,
                    "body": body,
                })

    return pages


def build_nav_tree(pages: list[dict[str, Any]], current_url: str) -> list[dict[str, Any]]:
    """Build hierarchical navigation tree."""
    # Build lookup tables
    page_by_url = {p["url"]: p for p in pages}
    page_by_title = {p["title"]: p for p in pages}

    # Root pages (no parent)
    root_pages = []
    for p in pages:
        parent = p["frontmatter"].get("parent")
        if not parent:
            root_pages.append(p)

    # Sort root pages by nav_order
    root_pages.sort(key=lambda p: p["frontmatter"].get("nav_order", 999))

    # Build tree recursively
    def build_node(page: dict[str, Any], parent_title: str | None = None) -> dict[str, Any]:
        url = page["url"]
        title = page["title"]
        has_children = page["frontmatter"].get("has_children", False)

        # Find children by matching parent title
        # Children are pages where:
        # - parent matches this page's title
        # - grand_parent matches this page's parent (if this page has a parent)
        children = []
        if has_children:
            for p in pages:
                p_parent = p["frontmatter"].get("parent")
                p_grand_parent = p["frontmatter"].get("grand_parent")

                # Match: parent == this page's title
                if p_parent == title:
                    # If this page has a parent, grand_parent must match
                    if parent_title:
                        if p_grand_parent == parent_title:
                            children.append(p)
                    else:
                        # This page is a root, child should not have grand_parent
                        if not p_grand_parent:
                            children.append(p)

        # Sort children by nav_order
        children.sort(key=lambda p: p["frontmatter"].get("nav_order", 999))

        # Build child nodes (passing this page's title as parent_title)
        child_nodes = [build_node(c, title) for c in children]

        # Check if this node or any descendant is active
        is_active = url == current_url
        has_active_child = any(
            c["is_active"] or c["has_active_child"] for c in child_nodes
        )

        return {
            "title": title,
            "url": url or "",
            "is_active": is_active,
            "has_active_child": has_active_child,
            "children": child_nodes,
        }

    return [build_node(p, None) for p in root_pages]


def get_breadcrumbs(page: dict[str, Any], pages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Build breadcrumb trail for a page."""
    breadcrumbs = []
    page_by_title = {p["title"]: p for p in pages}

    # Add current page
    breadcrumbs.append({"title": page["title"], "url": page["url"]})

    # Walk up parent chain
    current = page
    while current:
        parent = current["frontmatter"].get("parent")
        grand_parent = current["frontmatter"].get("grand_parent")

        if parent:
            # Find parent page by title
            parent_page = page_by_title.get(parent)
            if parent_page:
                breadcrumbs.insert(0, {"title": parent_page["title"], "url": parent_page["url"]})
                current = parent_page
            else:
                break
        else:
            break

    return breadcrumbs


def get_children(page: dict[str, Any], pages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Get child pages for a section."""
    title = page["title"]
    page_by_title = {p["title"]: p for p in pages}
    children = []

    for p in pages:
        parent = p["frontmatter"].get("parent")
        if parent == title:
            children.append({
                "title": p["title"],
                "url": p["url"],
                "nav_order": p["frontmatter"].get("nav_order", 999),
            })

    children.sort(key=lambda c: c["nav_order"])
    return children


def convert_image_links(body: str, calc_url_fn) -> str:
    """Convert Jekyll image links to Ryland format."""
    # Convert /assets/game/ references
    body = body.replace("/assets/game/", "{{ calc_url('assets/') }}")
    return body


def build_search_index(pages: list[dict[str, Any]], md: Markdown) -> list[dict[str, str]]:
    """Build search index for all pages."""
    index = []

    for page in pages:
        title = page["frontmatter"].get("title", page["file"].stem)
        url = page["url"]

        # Get plain text for search
        html = md.convert(page["body"])
        # Remove HTML tags
        text = re.sub(r"<[^>]+>", "", html)
        # Normalize whitespace
        text = " ".join(text.split())

        index.append({
            "title": title,
            "url": url,
            "text": text,
        })

    return index


def main():
    # Initialize Ryland
    ryland = Ryland(
        output_dir=OUTPUT_DIR,
        template_dir=TEMPLATE_DIR,
        url_root="",
    )

    # Clear output
    ryland.clear_output()

    # Setup markdown processor
    md = Markdown(
        extensions=[
            FencedCodeExtension(),
            TableExtension(),
            TocExtension(title="Table of contents", permalink=True),
        ]
    )

    # Scan pages
    print("Scanning pages...")
    pages = scan_pages()
    print(f"Found {len(pages)} pages")

    # Build and render each page
    print("Building pages...")
    for page in pages:
        url = page["url"]
        frontmatter = page["frontmatter"]
        body = page["body"]

        # Reset markdown processor
        md.reset()

        # Convert to HTML
        content = md.convert(body)
        toc = md.toc if hasattr(md, "toc") else ""

        # Build navigation tree
        nav_tree = build_nav_tree(pages, url)

        # Template context
        title = page["title"]
        has_children = frontmatter.get("has_children", False)
        children = get_children(page, pages) if has_children else []
        breadcrumbs = get_breadcrumbs(page, pages)

        # Select template
        if url == "":
            template = "home.html"
        elif has_children:
            template = "section.html"
        else:
            template = "page.html"

        # Render page
        output_path = f"{url}/index.html" if url else "index.html"
        ryland.render_template(
            template,
            output_path,
            {
                "title": title,
                "content": content,
                "toc": toc,
                "children": children,
                "breadcrumbs": breadcrumbs,
                "nav_tree": nav_tree,
            },
        )
        print(f"  {url or '/'}")

    # Build search index
    print("Building search index...")
    search_index = build_search_index(pages, md)
    search_json = json.dumps(search_index, indent=2)
    (OUTPUT_DIR / "search-index.json").write_text(search_json)

    # Copy pantry assets
    print("Copying static assets...")
    for item in PANTRY_DIR.iterdir():
        if item.is_file():
            ryland.copy_to_output(item)
            if item.suffix == '.css' or item.suffix == '.js':
                ryland.add_hash(item.name)
        elif item.is_dir():
            ryland.copy_to_output(item)

    print("Done!")


if __name__ == "__main__":
    main()
