"""Guard source-rule syntax without fetching websites or emulating Legado."""

import json
import re
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources" / "kakuyomu.json"


class KakuyomuSearchRulesTests(unittest.TestCase):
    def test_search_fields_explicitly_select_relative_xpath(self):
        source = json.loads(SOURCE.read_text(encoding="utf-8"))[0]
        # Legado auto-detects /..., but ./... otherwise enters the JSoup parser.
        # Keep the relative scope: //... would also widen intro extraction.
        for field in ("author", "bookUrl", "intro", "kind", "name"):
            with self.subTest(field=field):
                self.assertTrue(
                    source["ruleSearch"][field].startswith("@XPath:./"),
                    f"ruleSearch.{field} must explicitly use relative XPath",
                )


class KakuyomuBookInfoRulesTests(unittest.TestCase):
    def test_cover_rule_returns_only_first_publication_cover_or_empty(self):
        rule = json.loads(SOURCE.read_text(encoding="utf-8"))[0]["ruleBookInfo"]["coverUrl"]
        parts = rule.split("##")
        self.assertEqual(parts[0], "//script[@id='__NEXT_DATA__']/text()")
        # AnalyzeRule enables first-match extraction only with the final ###.
        self.assertEqual(len(parts), 4, "ordinary replacement would return the surrounding JSON")
        self.assertEqual(parts[2:], ["$1", "#"])
        pattern = re.compile(parts[1])
        cover = "https://cdn.kdkw.jp/cover_1000/322605/322605000538.webp"
        cases = (
            ('{"adminCoverImageUrl":"' + cover + '","promotionalImageUrl":null}', cover),
            ('{"adminCoverImageUrl":null}', ""),
            ('{"promotionalImageUrl":null}', ""),
        )
        for script, expected in cases:
            with self.subTest(script=script):
                # Bounded model of the verified first-match replacement branch;
                # real XPath/JVM verification is separate from this offline guard.
                match = pattern.search(script)
                result = pattern.sub(r"\g<1>", match.group(0), count=1) if match else ""
                self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
