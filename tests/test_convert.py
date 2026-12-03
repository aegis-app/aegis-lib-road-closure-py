"""変換の単体テスト (Node 版 convert.test.ts の移植)。"""

import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_road_closure import (
    build_road_closure_key,
    categorize_mlit_cause,
    categorize_nexco_title,
    is_nexco_closure_title,
    mlit_date_time,
    mlit_list_url,
    normalize_key_part,
    parse_mlit_list_page,
    parse_nexco_title,
    rfc822_to_jst_iso,
)

ROOT = Path(__file__).resolve().parent
FETCHED_AT = "2026-12-03T14:12:00+09:00"


def fixture(kind: str, name: str) -> str:
    return (ROOT / "fixtures" / kind / name).read_text(encoding="utf-8")


class TestMlit(unittest.TestCase):
    def test_tohoku_has_disaster_closures(self):
        result = parse_mlit_list_page(fixture("mlit", "list_82.html"), "82", FETCHED_AT)
        self.assertEqual(len(result.drafts), 349)
        categories = {d.category for d in result.drafts}
        self.assertIn("weather-disaster", categories)
        self.assertIn("planned-work", categories)
        self.assertTrue(any(d.winter for d in result.drafts))
        self.assertTrue(any(d.road_class == "prefectural" for d in result.drafts))

    def test_no_prefectural_tables_in_kanto_kyushu(self):
        for code in ("83", "89"):
            result = parse_mlit_list_page(
                fixture("mlit", f"list_{code}.html"), code, FETCHED_AT
            )
            self.assertTrue(
                all(d.road_class != "prefectural" for d in result.drafts)
            )

    def test_empty_page_is_empty_result(self):
        result = parse_mlit_list_page("<html><body></body></html>", "82", FETCHED_AT)
        self.assertEqual(result.drafts, [])
        self.assertEqual(result.failures, [])

    def test_unknown_prefecture_code_fails_only_that_table(self):
        html = '<tbody id="kokudoTable99"><tr class="roadClosedKokudoKisei_99"></tr></tbody>'
        result = parse_mlit_list_page(html, "82", FETCHED_AT)
        self.assertEqual(result.drafts, [])
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(result.failures[0].scope, "mlit:82/99")

    def test_list_url(self):
        self.assertEqual(
            mlit_list_url("82"),
            "https://www.road-info-prvs.mlit.go.jp/roadinfo/pc/pcTukokiseiList_82_1.html",
        )

    def test_date_time(self):
        self.assertEqual(
            mlit_date_time("2026/09/03", "09:00"), "2026-09-03T09:00:00+09:00"
        )
        self.assertIsNone(mlit_date_time("--/--/--", "--:--"))
        self.assertEqual(
            mlit_date_time("2026/09/03", "--:--"), "2026-09-03T00:00:00+09:00"
        )


class TestCategorize(unittest.TestCase):
    def test_mlit_causes(self):
        cases = {
            "事故": "accident",
            "落下物": "debris",
            "故障車": "vehicle",
            "緊急工事": "emergency-work",
            "災害工事": "emergency-work",
            "積雪": "weather-disaster",
            "災害等": "weather-disaster",
            "土砂崩れ": "weather-disaster",
            "道路損壊": "weather-disaster",
            "道路工事": "planned-work",
            "除草作業": "planned-work",
            "その他": "other",
            "不明": "other",
        }
        for text, category in cases.items():
            with self.subTest(text=text):
                self.assertEqual(categorize_mlit_cause(text), category)

    def test_nexco_titles(self):
        self.assertEqual(
            categorize_nexco_title("事故捜査に伴う夜間通行止め")[0], "accident"
        )
        self.assertEqual(
            categorize_nexco_title("大型重量物の落下による通行止め")[0], "debris"
        )
        self.assertEqual(
            categorize_nexco_title("緊急工事に伴う通行止め")[0], "emergency-work"
        )
        self.assertEqual(
            categorize_nexco_title("雪による通行止め")[0], "weather-disaster"
        )
        self.assertEqual(
            categorize_nexco_title("舗装補修工事を行います 夜間通行止め")[0],
            "planned-work",
        )


class TestNexcoTitle(unittest.TestCase):
    def test_closure_title_filter(self):
        self.assertTrue(
            is_nexco_closure_title("【E5】道央自動車道 緊急夜間通行止めのお知らせ")
        )
        self.assertTrue(
            is_nexco_closure_title("【E5】道央自動車道 夜間ランプ閉鎖のお知らせ")
        )
        self.assertFalse(
            is_nexco_closure_title("東北地方の降雨による通行止め解除のお知らせ")
        )
        self.assertFalse(
            is_nexco_closure_title("強風により通行止めとなる可能性があります")
        )
        self.assertFalse(
            is_nexco_closure_title("年末年始期間の高速道路における渋滞予測について")
        )
        self.assertFalse(
            is_nexco_closure_title(
                "【E51】東関東自動車道 緊急工事に伴う車線規制のお知らせ"
            )
        )

    def test_parse_pair(self):
        parsed = parse_nexco_title(
            "【E5】道央自動車道 長万部IC⇔豊浦IC（両方向）緊急夜間通行止めのお知らせ"
        )
        self.assertEqual(
            parsed,
            {
                "roadName": "道央自動車道",
                "routeCode": "E5",
                "direction": "両方向",
                "section": "長万部IC～豊浦IC",
                "sectionStart": "長万部IC",
                "sectionEnd": "豊浦IC",
            },
        )

    def test_parse_bare_code(self):
        parsed = parse_nexco_title(
            "C4 首都圏中央連絡自動車道 内外回り 牛久阿見IC～阿見東IC間 緊急通行止めのお知らせ"
        )
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["roadName"], "首都圏中央連絡自動車道")
        self.assertEqual(parsed["routeCode"], "C4")
        self.assertEqual(parsed["direction"], "内・外回り")
        self.assertEqual(parsed["section"], "牛久阿見IC～阿見東IC")

    def test_parse_down_line(self):
        parsed = parse_nexco_title(
            "【E51】東関東自動車道 下り線 佐倉IC～酒々井IC間 緊急工事に伴う通行止めのお知らせ"
        )
        self.assertEqual(parsed["direction"], "下り")

    def test_parse_summary_is_none(self):
        self.assertIsNone(
            parse_nexco_title("（第1報） 東北地方の降雨による通行止めのお知らせ")
        )
        self.assertIsNone(
            parse_nexco_title("大雨による通行止めのお知らせ【第3報（終報）】")
        )


class TestDateAndKey(unittest.TestCase):
    def test_rfc822(self):
        self.assertEqual(
            rfc822_to_jst_iso("Wed, 02 Dec 2026 17:28:44 +0900"),
            "2026-12-02T17:28:44+09:00",
        )
        self.assertEqual(
            rfc822_to_jst_iso("Wed, 02 Dec 2026 08:28:44 +0000"),
            "2026-12-02T17:28:44+09:00",
        )
        self.assertIsNone(rfc822_to_jst_iso("not a date"))

    def test_key_normalization(self):
        self.assertEqual(normalize_key_part("松浦市今福町 浦免"), "松浦市今福町浦免")
        self.assertEqual(normalize_key_part("長万部IC⇔豊浦IC"), "長万部IC～豊浦IC")
        self.assertEqual(
            build_road_closure_key("NEXCO東日本", "道央自動車道", "長万部IC⇔豊浦IC"),
            "road-closure:NEXCO東日本:道央自動車道:長万部IC～豊浦IC",
        )


if __name__ == "__main__":
    unittest.main()
