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


def chapter_date_fixture(ensure_ascii=True):
    """Small public-schema fixture, also consumed by the separate JVM check.

    Literal expected titles describe the result; Python does not execute the
    chapterName JavaScript. Missing/invalid dates sit beside valid dates so a
    capture crossing record boundaries cannot silently borrow the next date.
    """
    escaped_title = '引用 "二重" \\ 終端\\\n\t日😀 {"publishedAt":"偽の日付"}'
    cases = (
        ("直前", {"publishedAt": "2026-11-20T14:59:59.999Z"}, "直前（2026-11-20）"),
        (escaped_title, {"publishedAt": "2026-11-20T15:00:00.000Z"}, escaped_title + "（2026-11-21）"),
        ("欠落", {}, "欠落"),
        ("日本時刻", {"publishedAt": "2026-11-21T00:03:46+09:00"}, "日本時刻（2026-11-21）"),
        ("null", {"publishedAt": None}, "null"),
        ("对象", {"publishedAt": {}}, "对象"),
        ("嵌套对象", {"publishedAt": {"raw": {"value": "invalid"}}}, "嵌套对象"),
        ("正的偏移", {"publishedAt": "2026-11-21T00:30:00+14:00"}, "正的偏移（2026-11-20）"),
        ("閏日", {"publishedAt": "2024-02-29T23:59:59.9Z"}, "閏日（2024-03-01）"),
        ("存在しない日", {"publishedAt": "2024-02-30T00:00:00.000Z"}, "存在しない日"),
        ("平年", {"publishedAt": "2025-02-29T00:00:00Z"}, "平年"),
        ("負の偏移", {"publishedAt": "2026-11-20T20:30:00-05:00"}, "負の偏移（2026-11-21）"),
        ("壊れた日付", {"publishedAt": "not-a-date"}, "壊れた日付"),
        ("時差なし", {"publishedAt": "2026-11-20T15:00:00"}, "時差なし"),
        ("空", {"publishedAt": ""}, "空"),
        ("数値", {"publishedAt": 1795187026000}, "数値"),
        ("真偽", {"publishedAt": False}, "真偽"),
        ("時刻範囲外", {"publishedAt": "2026-11-20T24:00:00Z"}, "時刻範囲外"),
        ("偏移範囲外", {"publishedAt": "2026-11-20T00:00:00+24:00"}, "偏移範囲外"),
        ("百分秒", {"publishedAt": "2024-02-29T23:59:59.90Z"}, "百分秒（2024-03-01）"),
        ("年越し", {"publishedAt": "2026-12-31T15:00:00Z"}, "年越し（2027-01-01）"),
        ("別フィールド", {"otherTime": "2025-01-01T00:00:00Z", "publishedAt": "2026-11-20T15:03:46.000Z"}, "別フィールド（2026-11-21）"),
        ("最終欠落", {"otherTime": "2025-01-01T00:00:00Z"}, "最終欠落"),
    )
    episodes = []
    expected = []
    for index, (title, fields, expected_title) in enumerate(cases, 101):
        episode = {"__typename": "Episode", "id": str(index), "title": title, **fields}
        episodes.append(episode)
        expected.append({
            "title": expected_title,
            "url": "https://kakuyomu.jp/works/1177354054894027232/episodes/" + str(index),
        })
    body = json.dumps(
        {"cache": {"Episode:" + episode["id"]: episode for episode in episodes}},
        separators=(",", ":"), ensure_ascii=ensure_ascii,
    )
    return episodes, body, expected


class KakuyomuChapterDateRulesTests(unittest.TestCase):
    def test_chapter_list_keeps_whole_records_titles_and_order(self):
        toc = json.loads(SOURCE.read_text(encoding="utf-8"))[0]["ruleToc"]
        self.assertTrue(toc["chapterList"].startswith(":"))
        pattern = re.compile(toc["chapterList"][1:])
        for ensure_ascii in (False, True):
            with self.subTest(ensure_ascii=ensure_ascii):
                episodes, body, _ = chapter_date_fixture(ensure_ascii)
                matches = list(pattern.finditer(body))
                self.assertEqual([match[1] for match in matches], [e["id"] for e in episodes])
                # Assert complete records, including escaped quotes, backslashes,
                # braces, Unicode and each record's own absent/invalid date.
                self.assertEqual([json.loads(match[2]) for match in matches], episodes)
        self.assertEqual(
            toc["chapterUrl"],
            "@js:baseUrl.replace(/\\/$/, '') + '/episodes/' + result.get(1)",
        )

    def test_timestamp_syntax_requires_explicit_timezone_and_bounded_fields(self):
        rule = json.loads(SOURCE.read_text(encoding="utf-8"))[0]["ruleToc"]["chapterName"]
        # Bounded grammar guard only; this shared regex syntax can be exercised
        # by Python, while Date.parse/calendar/format behavior is checked in Rhino.
        grammar = rule.split("|| !/", 1)[1].split("/.test(publishedAt)", 1)[0]
        for value in (
            "2026-11-20T15:03:46.000Z",
            "2026-11-21T00:03:46+09:00",
            "2024-02-29T23:59:59.9-05:00",
        ):
            with self.subTest(value=value):
                self.assertIsNotNone(re.fullmatch(grammar, value))
        for value in (
            "", "invalid", "2026-11-20", "2026-11-20T15:03:46",
            "2026-13-20T00:00:00Z", "2026-11-00T00:00:00Z",
            "2026-11-20T24:00:00Z", "2026-11-20T00:60:00Z",
            "2026-11-20T00:00:60Z", "2026-11-20T00:00:00+24:00",
            "2026-11-20T00:00:00+09:60",
        ):
            with self.subTest(value=value):
                self.assertIsNone(re.fullmatch(grammar, value))

    def test_chapter_name_declares_jst_conversion_and_calendar_fallback(self):
        rule = json.loads(SOURCE.read_text(encoding="utf-8"))[0]["ruleToc"]["chapterName"]
        self.assertTrue(rule.startswith("@js:"))
        for required in (
            "JSON.parse(String(result.get(2)))",
            "var title = episode.title",
            "var publishedAt = episode.publishedAt",
            "typeof publishedAt !== 'string'",
            "Date.parse(publishedAt.replace(/\\.\\d+/, ''))",
            "!isFinite(time)",
            "new Date(publishedAt.slice(0, 19) + 'Z')",
            "localDate.toISOString().slice(0, 19) !== publishedAt.slice(0, 19)",
            "return title + '（' + new Date(time + 9 * 60 * 60 * 1000).toISOString().slice(0, 10) + '）'",
        ):
            with self.subTest(required=required):
                self.assertIn(required, rule)
        self.assertEqual(rule.count("return title;"), 2)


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
