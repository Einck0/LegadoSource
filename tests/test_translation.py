"""Offline contract/JS tests. No site, credentials, paid model or npm dependencies.

Node is optional for this Python-only runner; skipped JS checks are explicit.
The pinned native Rhino/HTTP acceptance probe is a separate, task-owned artifact,
not a claim made by these boundary-double tests.
"""

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "sources" / "kakuyomu.json"


def subscription_rule():
    spec = importlib.util.spec_from_file_location("translation_bundle", ROOT / "scripts" / "build-bundle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # No generator main: do not alter real generated artifacts or Git metadata.
    return module.build_subscription([], "[]\n")[0]


class TranslationContractTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))[0]

    def test_site_login_headers_and_chapter_boundary_are_preserved(self):
        self.assertEqual(self.source["loginUrl"], "https://kakuyomu.jp/auth/login")
        self.assertTrue(self.source["enabledCookieJar"])
        self.assertEqual(self.source["loginUi"], "")
        self.assertIn("Accept-Language", json.loads(self.source["header"]))
        self.assertEqual(self.source["ruleContent"]["nextContentUrl"], "")
        self.assertEqual(
            self.source["ruleContent"]["content"],
            "@css:.widget-episodeBody@html@js:LegadoTranslate.content(String(result), source)",
        )
        self.assertIn('{"translateToChinese":true}', self.source["variableComment"])

    def test_shared_identity_and_secure_transport_contract(self):
        library = self.source["jsLib"]
        self.assertIn(subscription_rule()[0]["sourceUrl"], library)
        for required in (
            "new base({", "base.DefaultImpls.getLoginInfo(reader)",
            "base.DefaultImpls.getLoginInfoMap(reader)", "String(source.getVariable())", "function content(html, source)",
            "if (!enabled(source)) return html", "new Packages.okhttp3.OkHttpClient.Builder()",
            ".followRedirects(false)", ".followSslRedirects(false)",
            ".retryOnConnectionFailure(false)", ".cookieJar(Packages.okhttp3.CookieJar.NO_COOKIES)",
            ".addNetworkInterceptor(rejectNonSuccess)", ".callTimeout(60000, unit)",
            "response.peekBody(1048577)", "context.retries >= 3",
        ):
            self.assertIn(required, library)
        for forbidden in ("new Packages.io.legado.app.data.entities.RssSource", "SourceHelp", "JavaAdapter", "java.ajax", "java.connect", "java.log", "getLoginHeader", "putLoginHeader", "cache.put", "setSourceUrl", "getDeclared", "trustAll", "max_completion_tokens"):
            self.assertNotIn(forbidden, library)
        # Credentials are read only from native encrypted login info at runtime.
        self.assertNotIn("sk-", json.dumps(self.source, ensure_ascii=False))
        self.assertNotIn("Authorization", self.source["header"])

    def test_protocol_is_plain_text_with_no_translation_gates(self):
        library = self.source["jsLib"]
        for required in (
            "Translate it in full, from beginning to end", "Output only the translated prose",
            "{role: 'user', content: text}", "return message.content;", "node.childNodes()", "node.getWholeText()",
        ):
            self.assertIn(required, library)
        for removed in ("restoreLayout", "original.rows.length", "⟦LGS", "function layout(",
                        "JSON.stringify(batch)", "finish_reason", "message.refusal", "message.content.trim", "译文 ID", "JSON.parse(value)"):
            self.assertNotIn(removed, library)

    def test_saved_javascript_behavior(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node unavailable: JS regression skipped; Python contracts are not JS execution")
        result = subprocess.run(
            [node, str(ROOT / "tests" / "test_translation_engine.js"), str(SOURCE_PATH)],
            input=json.dumps(subscription_rule()), text=True, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["pass"])
        self.assertIn(
            "chapter retry budget shared across blocks",
            report["checks"],
        )
        self.assertIn(
            "later block failure never returns or calls caller save",
            report["checks"],
        )


if __name__ == "__main__":
    unittest.main()
