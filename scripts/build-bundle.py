#!/usr/bin/env python3
"""Build the Legado batch-import JSON from individual source files."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCES_DIR = ROOT / "sources"
BUNDLE_PATH = SOURCES_DIR / "all.json"


def main() -> None:
    sources = []
    for path in sorted(SOURCES_DIR.glob("*.json")):
        if path.name == BUNDLE_PATH.name:
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, list):
            raise ValueError(f"{path} must contain a JSON array")
        sources.extend(value)
    BUNDLE_PATH.write_text(
        json.dumps(sources, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
