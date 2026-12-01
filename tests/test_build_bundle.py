"""Exercise bundle generation with isolated synthetic JSON, not live source rules."""

from datetime import datetime
from html import unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
from urllib.parse import parse_qs, unquote, urlsplit
import unittest


class DetailParser(HTMLParser):
    """Collect rendered links, text and active markup after Legado's unescape."""

    def __init__(self, description):
        super().__init__()
        self.links = []
        self.text = []
        self.active = []
        self.feed(unescape(description))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "iframe", "img") or any(k.startswith("on") for k in attrs):
            self.active.append((tag, attrs))
        if tag == "a":
            self.links.append(attrs["href"])

    def handle_data(self, data):
        self.text.append(data)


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
        self.subscription = self.root / "subscription"
        self.git("init", "--quiet")
        self.git("config", "core.hooksPath", "/dev/null")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--allow-empty", "--quiet", "-m", "Initialize fixture")

    def git(self, *args):
        result = subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, timeout=10,
            env={**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                 "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                 "GIT_AUTHOR_DATE": "2026-01-02T03:04:05+00:00",
                 "GIT_COMMITTER_DATE": "2026-01-02T03:04:05+00:00"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def catalog(self):
        return json.loads((self.subscription / "catalog.json").read_text(encoding="utf-8"))

    def book_items(self):
        return [item for item in self.catalog()["items"]
                if "/sources/" in item["link"] and not item["link"].endswith("/all.json")]

    def overview(self):
        return next(item for item in self.catalog()["items"] if item["link"].endswith("/sources/all.json"))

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

    def test_subscription_contract_and_import_targets(self):
        source = {"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid",
                  "bookSourceComment": "源简介", "bookSourceGroup": "小说"}
        self.write_source("a 空格&.json", [source])
        self.git("add", "sources")
        self.git("commit", "--quiet", "-m", "Add fixture")
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        rules = json.loads((self.subscription / "source.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rules), 1)
        rule = rules[0]
        self.assertEqual(rule["sourceUrl"],
                         "https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json")
        self.assertFalse(rule["singleUrl"])
        self.assertFalse(rule["enableJs"])
        self.assertTrue(rule["loadWithBaseUrl"])
        for field, expected in {
            "ruleArticles": "$.items[*]", "ruleTitle": "$.title", "ruleLink": "$.link",
            "ruleDescription": "$.description", "rulePubDate": "$.updated",
            "ruleNextPage": "$.next",
        }.items():
            self.assertEqual(rule[field], expected)
        catalog = self.catalog()
        self.assertEqual(catalog["next"], "")  # Non-empty rule enables snapshot cleanup in Legado.
        self.assertEqual(len(catalog["items"]), 3)
        targets = []
        rss_targets = []
        for item in catalog["items"]:
            for field in ("title", "link", "description", "updated"):
                self.assertIsInstance(item[field], str)
                self.assertTrue(item[field])
            detail = DetailParser(item["description"])
            self.assertFalse(detail.active)
            for link in detail.links:
                parsed = urlsplit(link)
                if parsed.scheme == "legado":
                    self.assertEqual(parsed.netloc, "import")
                    self.assertIn(parsed.path, ("/bookSource", "/rssSource"))
                    query = parse_qs(parsed.query)
                    self.assertEqual(set(query), {"src"})
                    self.assertEqual(len(query["src"]), 1)
                    target = query["src"][0]
                    self.assertEqual(urlsplit(target).netloc, "raw.githubusercontent.com")
                    relative = unquote(urlsplit(target).path.split("/main/", 1)[1])
                    imported = json.loads((self.root / relative).read_text())
                    if parsed.path == "/rssSource":
                        rss_targets.append(relative)
                        self.assertEqual(relative, "subscription/source.json")
                        self.assertEqual(imported, rules)
                    else:
                        targets.append(relative)
                        self.assertEqual(imported, [source])
        self.assertEqual(rss_targets, ["subscription/source.json"])
        self.assertEqual(targets.count("sources/all.json"), 2)
        self.assertEqual(targets.count("sources/a 空格&.json"), 1)
        item = self.book_items()[0]
        self.assertEqual(item["title"], "测试")
        self.assertEqual(item["updated"], self.git("log", "-1", "--format=%cI", "--", "sources/a 空格&.json"))
        self.assertEqual(
            datetime.fromisoformat(item["updated"]),
            datetime.fromisoformat("2026-01-02T03:04:05+00:00"),
        )
        self.assertIn("源简介", "".join(DetailParser(item["description"]).text))
        generated = {p.name: p.read_bytes() for p in self.subscription.iterdir()}
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual({p.name: p.read_bytes() for p in self.subscription.iterdir()}, generated)

    def test_legacy_subscription_finds_self_update_with_and_without_book_sources(self):
        # Published 088f586's selectors: the update entry needs only new catalog
        # content, not new installed rules. This is a schema/HTML check, not Android.
        legacy = {"ruleArticles": "$.items[*]", "ruleTitle": "$.title",
                  "ruleDescription": "$.description", "ruleLink": "$.link"}
        stable_key = "https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json"
        rule_url = "https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json"
        for count in (0, 1):
            with self.subTest(book_sources=count):
                if count:
                    self.write_source("one.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}])
                result = self.run_builder()
                self.assertEqual(result.returncode, 0, result.stderr)
                imported = json.loads((self.subscription / "source.json").read_text())
                self.assertEqual(len(imported), 1)
                rule = imported[0]
                self.assertEqual(rule["sourceUrl"], stable_key)
                for field, selector in legacy.items():
                    self.assertEqual(rule[field], selector)
                catalog = self.catalog()
                self.assertEqual(len(catalog["items"]), count + 2)
                self.assertEqual(len({item["link"] for item in catalog["items"]}), count + 2)
                item = catalog["items"][0]
                self.assertEqual(item["title"], "更新本订阅规则 · LegadoSource")
                # The old overview keeps its key, but can no longer hide the update
                # action behind a saved/starred body with that old origin+link.
                self.assertEqual(item["link"], rule_url)
                self.assertNotEqual(item["link"], self.overview()["link"])
                self.assertEqual(self.overview()["link"],
                                 "https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json")
                detail = DetailParser(item["description"])
                self.assertFalse(detail.active)
                updates = [link for link in detail.links if urlsplit(link).path == "/rssSource"]
                self.assertEqual(len(updates), 1)
                uri = urlsplit(updates[0])
                self.assertEqual((uri.scheme, uri.netloc), ("legado", "import"))
                self.assertEqual(parse_qs(uri.query), {"src": [rule_url]})
                self.assertIn("src=https%3A%2F%2F", updates[0])
                text = "".join(detail.text)
                for instruction in ("更新本订阅规则", "勾选", "确认", "取消不会更新"):
                    self.assertIn(instruction, text)
                self.assertFalse(any(urlsplit(link).path == "/bookSource" for link in detail.links))
                batch = DetailParser(self.overview()["description"])
                self.assertTrue(any(urlsplit(link).path == "/bookSource" for link in batch.links))
                self.assertIn("重新导入规则不等于重新请求目录", text)

    def test_rule_revision_is_stable_across_catalog_changes(self):
        self.assertEqual(self.run_builder().returncode, 0)
        rule_path = self.subscription / "source.json"
        original = rule_path.read_bytes()
        revision = json.loads(original)[0]["lastUpdateTime"]
        self.assertIs(type(revision), int)
        self.assertEqual(revision, 1796104800000)
        original_action = self.catalog()["items"][0]
        self.assertEqual(datetime.fromisoformat(original_action["updated"]).timestamp() * 1000, revision)
        # Book changes affect the catalog, not the subscription revision or saved
        # action body: its stable URL always fetches the latest rules.
        for comment in ("首次", "修改"):
            self.write_source("a.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid",
                                         "bookSourceComment": comment}])
            self.assertEqual(self.run_builder().returncode, 0)
            self.assertEqual(rule_path.read_bytes(), original)
            self.assertEqual(self.catalog()["items"][0], original_action)
        (self.sources / "a.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual(rule_path.read_bytes(), original)
        self.assertEqual(self.catalog()["items"][0], original_action)

    def test_subscription_tracks_add_modify_delete_even_without_declared_time(self):
        first = {"bookSourceName": "甲", "bookSourceUrl": "https://a.example.invalid"}
        second = {"bookSourceName": "乙", "bookSourceUrl": "https://b.example.invalid"}
        self.write_source("a.json", [first])
        self.assertEqual(self.run_builder().returncode, 0)
        before = self.book_items()[0]
        self.write_source("b.json", [second])
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual([i["title"] for i in self.book_items()], ["甲", "乙"])
        self.write_source("a.json", [{**first, "bookSourceComment": "新简介"}])
        self.assertEqual(self.run_builder().returncode, 0)
        changed = self.book_items()[0]
        self.assertEqual(changed["link"], before["link"])
        self.assertNotEqual(changed["description"], before["description"])
        self.assertIn("新简介", "".join(DetailParser(changed["description"]).text))
        (self.sources / "a.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual([i["title"] for i in self.book_items()], ["乙"])
        self.assertEqual(json.loads(self.bundle.read_text()), [second])
        (self.sources / "b.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual(len(self.catalog()["items"]), 2)
        self.assertIn("0 个书源", "".join(DetailParser(self.overview()["description"]).text))

    def test_detail_is_safe_after_legado_html_unescape(self):
        attack = '<script>alert(1)</script><img src=x onerror="evil()"> & &#60;tag&#62; ]]> "'
        source = {"bookSourceName": attack, "bookSourceUrl": "https://example.invalid/?a=1&b=2",
                  "bookSourceGroup": attack, "bookSourceComment": attack}
        self.write_source('a "&雪.json', [source])
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        detail = DetailParser(self.book_items()[0]["description"])
        self.assertFalse(detail.active)
        self.assertIn(attack, "".join(detail.text))
        for link in detail.links:
            self.assertIn(urlsplit(link).scheme, ("legado", "https"))
            self.assertNotIn('"', link)
        self.assertIn("sources/a%20%22%26%E9%9B%AA.json",
                      parse_qs(urlsplit(detail.links[0]).query)["src"][0])

    def test_invalid_subscription_metadata_preserves_all_outputs(self):
        source = {"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}
        self.write_source("a.json", [source])
        self.assertEqual(self.run_builder().returncode, 0)
        original = {p: p.read_bytes() for p in [self.bundle, *self.subscription.iterdir()]}
        for field, value in [("bookSourceComment", {}), ("bookSourceGroup", []),
                             ("lastUpdateTime", "yesterday"), ("lastUpdateTime", -1)]:
            with self.subTest(field=field, value=value):
                self.write_source("a.json", [{**source, field: value}])
                result = self.run_builder()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(field, result.stderr)
                self.assertEqual({p: p.read_bytes() for p in original}, original)

    def test_workflow_stages_new_subscription_and_skips_unchanged_push(self):
        workflow = (SCRIPT.parents[1] / ".github/workflows/build-bundle.yml").read_text()
        block = textwrap.dedent(workflow.split("run: |\n", 1)[1])
        # Intercept only the external push; staging and commit use real temporary Git.
        push_boundary = '''
        git() {
          if [[ "$1" == push ]]; then
            printf '%s\\n' "$*" >> push-trace.txt
          else
            command git "$@"
          fi
        }
        '''
        source = {"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}
        self.write_source("a.json", [source])
        self.git("add", "sources/a.json")
        self.git("commit", "--quiet", "-m", "Add source")
        self.assertEqual(self.run_builder().returncode, 0)
        command = textwrap.dedent(push_boundary) + block
        commits = []
        for run in range(2):
            self.assertEqual(self.run_builder().returncode, 0)
            result = subprocess.run(["bash", "-c", command], cwd=self.root,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            if run == 0:
                changed = self.git("show", "--format=", "--name-only", "HEAD").splitlines()
                self.assertEqual(changed, ["sources/all.json", "subscription/catalog.json",
                                           "subscription/source.json"])
            commits.append(self.git("rev-parse", "HEAD"))
            self.assertEqual((self.root / "push-trace.txt").read_text(), "push origin HEAD:main\n")
        self.assertEqual(commits[0], commits[1])

    def test_translation_config_is_native_encrypted_login_ui_not_public_values(self):
        self.write_source("one.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}])
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        rule = json.loads((self.subscription / "source.json").read_text(encoding="utf-8"))[0]
        fields = json.loads(rule["loginUi"])
        self.assertEqual([(item["name"], item["type"]) for item in fields[:4]], [
            ("url", "text"), ("apiKey", "password"), ("model", "text"), ("maxChars", "text"),
        ])
        self.assertEqual(fields[4]["type"], "button")
        self.assertEqual(fields[4]["action"], "source.removeLoginInfo();")
        self.assertFalse(rule["enabledCookieJar"])
        self.assertFalse(rule["enableJs"])  # Login JS is separate from article WebView JS.
        self.assertTrue(rule["loginUrl"].startswith("@js:function login()"))
        self.assertIn("source.getLoginInfoMap()", rule["loginUrl"])
        for forbidden in ("putLoginHeader", "cache.put", "java.ajax", "java.connect", "sk-"):
            self.assertNotIn(forbidden, json.dumps(rule, ensure_ascii=False))
        # No entered values are serialized in the source/catalog; generator only defines fields.
        self.assertNotIn("apiKey", json.dumps(self.catalog(), ensure_ascii=False))
        before = {path.name: path.read_bytes() for path in self.subscription.glob("*.json")}
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.subscription.glob("*.json")})

    def test_no_individual_sources_generates_empty_array(self):
        self.bundle.write_text("[]", encoding="utf-8")
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.bundle.read_bytes(), b"[]\n")


if __name__ == "__main__":
    unittest.main()
