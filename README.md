# md-from-url

Simple, local, open-source URL → clean Markdown CLI using ScrapeGraphAI.

## Features

- 🌐 Converts web pages to clean Markdown
- 📄 Supports PDF text extraction (no OCR)
- 🚀 Fast rendering with Playwright (JS support)
- 🧹 Removes boilerplate/navigation using Trafilatura
- 📁 Supports multiple URLs and batch processing
- 🎯 Optional CSS selector targeting
- 📤 Outputs to stdout or files

## Prerequisites

- Node.js and npm (for Playwright browser automation)
- Python 3.8 or higher

## Installation

### Using uv (Recommended)

[uv](https://github.com/astral-sh/uv) is a fast Python package manager written in Rust:

```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install md-from-url directly from GitHub
uv tool install git+https://github.com/gdbenson/md-from-url

# Install from local directory
uv tool install .

# Or for development (editable install)
uv tool install -e .
```

### Using pip

```bash
# From local directory
pip install .

# For development
pip install -e .
```

### Using pipx

For isolated installation:

```bash
pipx install .
```

## Usage

### Basic Usage

```bash
# Convert a single URL to stdout
md-from-url https://example.com > page.md

# Convert multiple URLs to files
md-from-url https://a.com https://b.com -o output/

# Convert PDF to Markdown
md-from-url https://arxiv.org/pdf/2310.06825.pdf > paper.md
```

### Advanced Options

```bash
# Disable JavaScript rendering (faster)
md-from-url https://site.com --no-js > page.md

# Target specific content with CSS selector
md-from-url https://site.com --css "main,article,.content" > page.md

# Show browser window (for debugging)
md-from-url https://site.com --visible > page.md

# Custom filename for single URL
md-from-url https://example.com -o output/ -f custom-name

# Bypass boilerplate removal (raw HTML→MD conversion)
md-from-url https://site.com --raw > page.md

# Custom load state
md-from-url https://site.com --load-state networkidle > page.md
```

## Command-line Options

- `urls`: One or more URLs (HTML or PDF) to convert
- `-o, --out`: Output directory; if omitted, single URL prints to stdout
- `-f, --filename`: Explicit filename for output (only valid with single URL and -o)
- `--no-js`: Disable JS rendering (faster)
- `--visible`: Show the browser (default headless)
- `--load-state`: Playwright load state: "domcontentloaded" (default), "load", or "networkidle"
- `--css`: Optional CSS selector to focus (e.g., 'main,article,.post')
- `--raw`: Bypass boilerplate removal (emit raw HTML→MD conversion)

## How It Works

1. **URL Analysis**: Detects PDF vs HTML content
2. **Content Extraction**:
   - HTML: Uses Playwright for JS rendering, Trafilatura for main content extraction
   - PDF: Extracts text directly (no OCR)
3. **Markdown Conversion**: Converts clean content to Markdown
4. **Output**: Prints to stdout or saves to files

## Dependencies

- `requests`: HTTP requests and PDF downloading
- `scrapegraphai`: Playwright-based HTML loading
- `trafilatura`: Main content extraction and boilerplate removal
- `pypdf`: PDF text extraction
- `lxml`: CSS selector support

## License

MIT License - see LICENSE file for details.
