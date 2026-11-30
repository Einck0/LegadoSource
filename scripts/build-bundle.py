#!/usr/bin/env python3
"""Build the Legado batch-import JSON from individual source files."""

import json
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
SOURCES_DIR = ROOT / "sources"
BUNDLE_PATH = SOURCES_DIR / "all.json"


def main() -> None:
    """Validate individual files before replacing the generated collection."""
    sources = []
    seen_urls = set()
    for path in sorted(SOURCES_DIR.glob("*.json")):
        if path.name == BUNDLE_PATH.name:
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, list):
            raise ValueError(f"{path} must contain a JSON array")
        if len(value) != 1 or not isinstance(value[0], dict):
            raise ValueError(f"{path} must contain exactly one source object")
        source = value[0]
        name = source.get("bookSourceName")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{path}: bookSourceName must be a non-empty string")
        url = source.get("bookSourceUrl")
        if not isinstance(url, str) or not url or any(c.isspace() for c in url):
            raise ValueError(f"{path}: bookSourceUrl must be an HTTP(S) URL")
        parsed_url = urlsplit(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.hostname:
            raise ValueError(f"{path}: bookSourceUrl must be an HTTP(S) URL")
        if url in seen_urls:
            raise ValueError(f"{path}: duplicate bookSourceUrl: {url}")
        seen_urls.add(url)
        sources.append(source)
    BUNDLE_PATH.write_text(
        json.dumps(sources, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
