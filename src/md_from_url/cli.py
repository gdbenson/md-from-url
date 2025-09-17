#!/usr/bin/env python3
"""
md-from-url — Simple, local, open-source URL -> clean Markdown CLI using ScrapeGraphAI.

Defaults:
  - Renders JS with Playwright (headless)
  - Removes boilerplate/nav using Trafilatura main-content extraction
  - Prints Markdown to stdout for a single URL, or writes files for multiple URLs with -o

Usage:
  md-from-url https://example.com > page.md
  md-from-url https://a.com https://b.com -o out/
  md-from-url https://arxiv.org/pdf/2310.06825.pdf > paper.md   # text PDFs (no OCR)
  # Optional:
  md-from-url https://site.com/app --no-js --css "main,article" > app.md
"""

import argparse
import asyncio
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Optional, Dict

import requests

# HTML loader & utilities from ScrapeGraphAI
from scrapegraphai.docloaders.chromium import ChromiumLoader           # Playwright-based loader (JS support)
from scrapegraphai.utils.convert_to_md import convert_to_md            # HTML -> Markdown (drops link markup by design)
# NOTE: convert_to_md intentionally ignores styles/links; we rely on extraction to drop nav entirely.  # docs: utils convert_to_md

# Main-content extractor (boilerplate removal)
import trafilatura  # robust article/main-content extractor with output_format="markdown"

# Text PDFs (no OCR)
from pypdf import PdfReader

PDF_CT = "application/pdf"

def is_pdf_url(url: str) -> bool:
    """Cheap PDF detector: .pdf suffix or HEAD content-type."""
    u = url.lower().split("?", 1)[0]
    if u.endswith(".pdf"):
        return True
    try:
        r = requests.head(url, allow_redirects=True, timeout=8)
        return PDF_CT in (r.headers.get("content-type", "").lower())
    except Exception:
        return False

def slug(url: str, maxlen: int = 80) -> str:
    s = re.sub(r"^https?://", "", url)
    s = re.sub(r"[^\w\-]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return (s[:maxlen] or "page") + ".md"

def pdf_to_markdown_from_url(url: str) -> str:
    """Download a text PDF and return simple page-structured Markdown. (No OCR.)"""
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tf:
            for chunk in r.iter_content(1 << 15):
                tf.write(chunk)
            tmp = tf.name
    try:
        reader = PdfReader(tmp)
        parts = []
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            parts.append(f"# Page {i}\n\n{text.strip()}\n")
        return ("\n".join(parts)).strip() + "\n"
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass

async def html_urls_to_markdown(
    urls,
    headless: bool = True,
    js: bool = True,
    load_state: str = "domcontentloaded",
    css_selector: Optional[str] = None,
    extractor: str = "trafilatura",
) -> Dict[str, str]:
    """
    Fetch HTML pages (with JS if desired) and return {url: markdown}.
    Default extractor=trafilatura removes boilerplate/nav before Markdown.
    """
    loader = ChromiumLoader(
        urls=list(urls),
        backend="playwright",
        headless=headless,
        requires_js_support=js,
        load_state=load_state,
    )
    results: Dict[str, str] = {}

    # Iterate asynchronously as pages load
    async for doc in loader.alazy_load():
        src = doc.metadata.get("source") or ""
        html = doc.page_content or ""

        # Optional: keep only targeted sections
        if css_selector:
            try:
                from lxml import html as lhtml
                tree = lhtml.fromstring(html)
                parts = tree.cssselect(css_selector)
                if parts:
                    html = "".join(lhtml.tostring(p, encoding="unicode") for p in parts)
            except Exception:
                pass  # fallback to full page

        md: str = ""
        if extractor == "trafilatura":
            # Trafilatura does boilerplate removal; outputs Markdown directly.
            md = trafilatura.extract(
                html,
                url=src,
                output_format="markdown",
                with_metadata=False,
                include_tables=True,
                include_links=False,  # keep output lean
            ) or ""
            if not md:
                # Fallback: basic HTML -> MD if extraction failed
                md = convert_to_md(html, url=src) or ""
        elif extractor == "none":
            md = convert_to_md(html, url=src) or ""
        else:
            md = convert_to_md(html, url=src) or ""

        results[src] = md
    return results

def parse_args():
    p = argparse.ArgumentParser(
        description="Fetch URL(s) (HTML or PDF) and print clean Markdown. Defaults remove boilerplate."
    )
    p.add_argument("urls", nargs="+", help="One or more URLs (HTML or PDF)")
    p.add_argument("-o", "--out", help="Output directory; if omitted, single URL prints to stdout")
    p.add_argument("-f", "--filename", help="Explicit filename for the output (only valid with single URL and -o)")
    # Simple toggles; defaults favor robustness:
    p.add_argument("--no-js", action="store_true", help="Disable JS rendering (faster)")
    p.add_argument("--visible", action="store_true", help="Show the browser (default headless)")
    p.add_argument("--load-state", default="domcontentloaded",
                   help='Playwright load state: "domcontentloaded" (default), "load", or "networkidle"')
    # Optional focus:
    p.add_argument("--css", dest="css_selector",
                   help="Optional CSS selector to focus (e.g., 'main,article,.post')")
    # Escape hatch:
    p.add_argument("--raw", action="store_true",
                   help="Bypass boilerplate removal (emit raw HTML->MD conversion)")
    return p.parse_args()

def main():
    args = parse_args()

    # If filename is specified without out, default to current directory
    if args.filename and not args.out:
        args.out = "."

    outdir = Path(args.out).expanduser().resolve() if args.out else None
    headless = not args.visible
    js = not args.no_js

    # Validate filename option
    if args.filename and len(args.urls) > 1:
        print("Error: --filename can only be used with a single URL", file=sys.stderr)
        sys.exit(1)

    # Split into PDF vs HTML sets
    pdf_urls, html_urls = [], []
    for u in args.urls:
        (pdf_urls if is_pdf_url(u) else html_urls).append(u)

    results: Dict[str, str] = {}

    # HTML first (default = boilerplate removal on)
    if html_urls:
        extractor = "none" if args.raw else "trafilatura"
        html_md = asyncio.run(
            html_urls_to_markdown(
                html_urls,
                headless=headless,
                js=js,
                load_state=args.load_state,
                css_selector=args.css_selector,
                extractor=extractor,
            )
        )
        results.update(html_md)

    # PDFs (no OCR)
    for u in pdf_urls:
        try:
            results[u] = pdf_to_markdown_from_url(u)
        except Exception as e:
            print(f"[warn] PDF failed: {u}: {e}", file=sys.stderr)
            results[u] = ""

    # Output
    if not outdir:
        if len(args.urls) == 1:
            sys.stdout.write(results.get(args.urls[0], ""))
        else:
            for i, u in enumerate(args.urls):
                if i:
                    sys.stdout.write("\n\n---\n\n")
                sys.stdout.write(results.get(u, ""))
    else:
        outdir.mkdir(parents=True, exist_ok=True)
        written_files = []
        for u in args.urls:
            if args.filename and len(args.urls) == 1:
                filename = args.filename if args.filename.endswith('.md') else f"{args.filename}.md"
                output_path = outdir / filename
            else:
                output_path = outdir / slug(u)

            output_path.write_text(results.get(u, ""), encoding="utf-8")
            written_files.append(output_path.resolve())

        if len(written_files) == 1:
            print(f"[ok] wrote markdown to {written_files[0]}", file=sys.stderr)
        else:
            print(f"[ok] wrote {len(written_files)} file(s) to {outdir}", file=sys.stderr)
            for file_path in written_files:
                print(f"  {file_path}", file=sys.stderr)

if __name__ == "__main__":
    main()