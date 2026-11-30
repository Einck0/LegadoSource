"""Guard source-rule syntax without fetching websites or emulating Legado."""

import json
from pathlib import Path
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "sources" / "kakuyomu.json"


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


if __name__ == "__main__":
    unittest.main()
