"""Exercise bundle generation with isolated synthetic JSON, not live source rules."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build-bundle.py"


class BuildBundleTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="legado-bundle-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "scripts").mkdir()
        shutil.copy2(SCRIPT, self.root / "scripts" / SCRIPT.name)
        self.sources = self.root / "sources"
        self.sources.mkdir()
        self.bundle = self.sources / "all.json"

    def write_source(self, filename, value):
        (self.sources / filename).write_text(
            json.dumps(value, ensure_ascii=False), encoding="utf-8"
        )

    def run_builder(self):
        return subprocess.run(
            [sys.executable, str(self.root / "scripts" / SCRIPT.name)],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=10,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )

    def test_sorted_deterministic_bundle_excludes_existing_bundle(self):
        first = {"bookSourceName": "甲", "bookSourceUrl": "https://a.example.invalid"}
        last = {"bookSourceName": "乙", "bookSourceUrl": "https://z.example.invalid"}
        self.write_source("z.json", [last])
        self.write_source("a.json", [first])
        self.bundle.write_text("old bundle is not an input", encoding="utf-8")

        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = (json.dumps([first, last], ensure_ascii=False, indent=2) + "\n").encode()
        self.assertEqual(self.bundle.read_bytes(), expected)
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.bundle.read_bytes(), expected)

    def test_invalid_input_preserves_existing_bundle(self):
        source = {"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}
        self.write_source("a.json", [source])
        cases = [
            ({}, "JSON array"),
            ([], "exactly one source object"),
            ([source, source], "exactly one source object"),
            ([None], "exactly one source object"),
            ([{"bookSourceUrl": "https://other.example.invalid"}], "bookSourceName"),
            ([{**source, "bookSourceName": " "}], "bookSourceName"),
            ([{**source, "bookSourceName": 42}], "bookSourceName"),
            ([{"bookSourceName": "测试"}], "bookSourceUrl"),
            ([{**source, "bookSourceUrl": 42}], "bookSourceUrl"),
            ([{**source, "bookSourceUrl": "https://"}], "bookSourceUrl"),
            ([{**source, "bookSourceUrl": "ftp://example.invalid"}], "bookSourceUrl"),
            ([{**source, "bookSourceUrl": " https://example.invalid"}], "bookSourceUrl"),
        ]
        original = b"existing bundle must survive validation errors\n"
        self.bundle.write_bytes(original)
        for value, message in cases:
            with self.subTest(value=value):
                self.write_source("z.json", value)
                result = self.run_builder()
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(message, result.stderr)
                self.assertEqual(self.bundle.read_bytes(), original)

    def test_duplicate_url_preserves_existing_bundle(self):
        source = {"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}
        self.write_source("a.json", [source])
        self.write_source("b.json", [{**source, "bookSourceName": "重复"}])
        self.bundle.write_bytes(b"unchanged\n")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("duplicate bookSourceUrl", result.stderr)
        self.assertEqual(self.bundle.read_bytes(), b"unchanged\n")

    def test_malformed_json_preserves_existing_bundle(self):
        (self.sources / "a.json").write_text("[", encoding="utf-8")
        self.bundle.write_bytes(b"unchanged\n")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("JSONDecodeError", result.stderr)
        self.assertEqual(self.bundle.read_bytes(), b"unchanged\n")

    def test_no_individual_sources_generates_empty_array(self):
        self.bundle.write_text("[]", encoding="utf-8")
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.bundle.read_bytes(), b"[]\n")


if __name__ == "__main__":
    unittest.main()
