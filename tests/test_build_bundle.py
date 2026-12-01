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
        return json.loads((self.subscription / "catalog-v2.json").read_text(encoding="utf-8"))

    def book_items(self):
        return [entry for entry in self.catalog()["entries"] if entry["kind"] == "source"]

    def console(self):
        return self.catalog()["entries"][0]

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
            "ruleTitle": "$.title", "ruleLink": "$.link",
            "ruleDescription": "$.description", "rulePubDate": "$.updated",
            "ruleNextPage": "$.next",
        }.items():
            self.assertEqual(rule[field], expected)
        catalog = self.catalog()
        self.assertEqual(catalog["next"], "")  # Non-empty rule enables snapshot cleanup in Legado.
        self.assertEqual(len(catalog["entries"]), 2)
        targets = []
        rss_targets = []
        for item in catalog["entries"]:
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
                        self.assertEqual(parse_qs(urlsplit(target).query),
                                         {"revision": [str(rule["lastUpdateTime"])]})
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

    def test_v2_console_only_and_retired_catalog_removed(self):
        namespace = "https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json"
        current = namespace.replace("catalog.json", "catalog-v2.json")
        self.subscription.mkdir()
        retired = self.subscription / "catalog.json"
        retired.write_text('{"items": []}')
        for count in (0, 1):
            with self.subTest(book_sources=count):
                if count:
                    self.write_source("one.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}])
                result = self.run_builder()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(retired.exists())
                imported = json.loads((self.subscription / "source.json").read_text())
                self.assertEqual(len(imported), 1)
                rule = imported[0]
                self.assertEqual(rule["sourceUrl"], namespace)
                self.assertEqual(rule["sortUrl"], "当前目录 v2::" + current)
                self.assertIn("d.contractVersion !== 2", rule["ruleArticles"])
                self.assertIn("!Array.isArray(d.entries)", rule["ruleArticles"])
                self.assertIn("throw new Error", rule["ruleArticles"])
                self.assertTrue(rule["ruleArticles"].endswith("</js>$.entries[*]"))
                self.assertNotIn("items", rule["ruleArticles"])
                catalog = self.catalog()
                self.assertEqual(set(catalog), {"contractVersion", "entries", "next"})
                self.assertEqual(catalog["contractVersion"], 2)
                self.assertEqual(len(catalog["entries"]), count + 1)
                self.assertEqual(len({item["link"] for item in catalog["entries"]}), count + 1)
                for item in catalog["entries"]:
                    self.assertTrue(item["link"].startswith(current + "#" + item["id"] + "-"))
                    self.assertRegex(item["link"], r"-[a-f0-9]{24}$")
                console = self.console()
                self.assertEqual(console["kind"], "control")
                self.assertEqual(console["title"], "LegadoSource · 当前版本")
                detail = DetailParser(console["description"])
                self.assertFalse(detail.active)
                actions = {urlsplit(link).path: parse_qs(urlsplit(link).query)["src"][0]
                           for link in detail.links if urlsplit(link).scheme == "legado"}
                self.assertEqual(actions, {
                    "/rssSource": namespace.replace("catalog.json", "source.json") + "?revision=" + str(rule["lastUpdateTime"]),
                    "/bookSource": "https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json",
                })
                text = "".join(detail.text)
                for instruction in ("更新本订阅规则", "勾选", "确认", "取消不会更新", "当前分区：当前目录 v2"):
                    self.assertIn(instruction, text)
                self.assertNotIn("LegadoSource · 全部导入", text)

    def test_rule_revision_stable_but_console_key_tracks_content(self):
        self.assertEqual(self.run_builder().returncode, 0)
        rule_path = self.subscription / "source.json"
        original = rule_path.read_bytes()
        revision = json.loads(original)[0]["lastUpdateTime"]
        self.assertIs(type(revision), int)
        self.assertGreater(revision, 1796104800000)
        original_console = self.console()
        self.assertEqual(datetime.fromisoformat(original_console["updated"]).timestamp() * 1000, revision)
        previous = original_console
        for comment in ("首次", "修改"):
            self.write_source("a.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid",
                                         "bookSourceComment": comment}])
            self.assertEqual(self.run_builder().returncode, 0)
            self.assertEqual(rule_path.read_bytes(), original)
            self.assertNotEqual(self.console()["link"], previous["link"])
            previous = self.console()
        (self.sources / "a.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual(rule_path.read_bytes(), original)
        self.assertEqual(self.console(), original_console)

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
        self.assertNotEqual(changed["link"], before["link"])
        self.assertNotEqual(changed["description"], before["description"])
        self.assertIn("新简介", "".join(DetailParser(changed["description"]).text))
        (self.sources / "a.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual([i["title"] for i in self.book_items()], ["乙"])
        self.assertEqual(json.loads(self.bundle.read_text()), [second])
        (self.sources / "b.json").unlink()
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertEqual(len(self.catalog()["entries"]), 1)
        self.assertIn("0 个书源", "".join(DetailParser(self.console()["description"]).text))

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
        self.assertIn("if: github.ref == 'refs/heads/main'", workflow)
        self.assertIn("permissions: {}", workflow)
        self.assertNotIn("--force", block)
        self.assertEqual(subprocess.run(["bash", "-n"], input=block, text=True,
                                       capture_output=True).returncode, 0)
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
        self.subscription.mkdir()
        (self.subscription / "catalog.json").write_text('{"items":[]}')
        self.git("add", "subscription/catalog.json")
        self.git("commit", "--quiet", "-m", "Old published catalog")
        # An unrelated untracked file must not cross the explicit staging boundary.
        (self.subscription / "notes.txt").write_text("not a generated product")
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
                self.assertEqual(changed, ["sources/all.json", "subscription/catalog-v2.json",
                                           "subscription/catalog.json", "subscription/source.json"])
                changes = self.git("show", "--format=", "--name-status", "HEAD").splitlines()
                self.assertIn("A\tsubscription/catalog-v2.json", changes)
                self.assertIn("D\tsubscription/catalog.json", changes)
                self.assertEqual(self.git("ls-files", "subscription/notes.txt"), "")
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

    @unittest.skipUnless(shutil.which("node"), "Node is needed to exercise the schema guard")
    def test_schema_guard_rejects_non_v2_instead_of_empty_success(self):
        self.assertEqual(self.run_builder().returncode, 0)
        rule = json.loads((self.subscription / "source.json").read_text())[0]
        guard = rule["ruleArticles"].split("</js>")[0].removeprefix("<js>")
        program = r'''
        const assert = require('assert');
        const fs = require('fs');
        const {guard, catalog} = JSON.parse(fs.readFileSync(0, 'utf8'));
        const parse = body => { let result = JSON.stringify(body); return eval(guard); };
        assert.equal(parse(catalog), JSON.stringify(catalog));
        assert.equal(parse({contractVersion:2, entries:[]}), '{"contractVersion":2,"entries":[]}');
        for (const body of [{items:[]}, {contractVersion:1,entries:[]},
             {contractVersion:'2',entries:[]}, {contractVersion:2,entries:null},
             {contractVersion:2,entries:{}}, {contractVersion:2,items:[]}]) {
          assert.throws(() => parse(body), /订阅目录协议不匹配/);
        }
        '''
        result = subprocess.run(["node", "-e", program], input=json.dumps({"guard": guard, "catalog": self.catalog()}),
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_presentation_key_changes_with_rule_revision_and_source_metadata(self):
        self.write_source("a.json", [{"bookSourceName": "测试", "bookSourceUrl": "https://example.invalid"}])
        self.assertEqual(self.run_builder().returncode, 0)
        before = self.catalog()["entries"]
        script = self.root / "scripts" / SCRIPT.name
        original_revision = json.loads((self.subscription / "source.json").read_text())[0]["lastUpdateTime"]
        script.write_text(script.read_text().replace(str(original_revision), str(original_revision + 1)))
        self.assertEqual(self.run_builder().returncode, 0)
        after = self.catalog()["entries"]
        self.assertNotEqual(before[0]["link"], after[0]["link"])
        self.assertEqual(before[1], after[1])
        self.git("add", "sources/a.json")
        self.git("commit", "--quiet", "-m", "Metadata now has commit time")
        self.assertEqual(self.run_builder().returncode, 0)
        self.assertNotEqual(after[1]["link"], self.book_items()[0]["link"])
        self.assertNotEqual(after[1]["updated"], self.book_items()[0]["updated"])

    def test_failed_validation_does_not_retire_old_payload(self):
        self.subscription.mkdir()
        retired = self.subscription / "catalog.json"
        retired.write_text('{"items":[]}')
        self.write_source("a.json", {})
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(retired.read_text(), '{"items":[]}')
        self.assertFalse((self.subscription / "catalog-v2.json").exists())

    def test_no_individual_sources_generates_empty_array(self):
        self.bundle.write_text("[]", encoding="utf-8")
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.bundle.read_bytes(), b"[]\n")


if __name__ == "__main__":
    unittest.main()
