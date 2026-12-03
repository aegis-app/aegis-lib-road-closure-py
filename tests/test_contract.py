"""言語間契約テスト。

共有フィクスチャに対する Python 版の出力 (to_dict) が、
Node 版の出力そのものである期待値 JSON
(tests/fixtures/expected/) と完全一致することを固定する
(SPLIT-PLAN §7.2)。
"""

import json
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_road_closure import (
    nexco_item_to_draft,
    parse_mlit_list_page,
    parse_nexco_rss,
)

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
EXPECTED = FIXTURES / "expected"
FETCHED_AT = "2026-12-03T14:12:00+09:00"


def fixture(kind: str, name: str) -> str:
    return (FIXTURES / kind / name).read_text(encoding="utf-8")


def expected(name: str):
    return json.loads((EXPECTED / name).read_text(encoding="utf-8"))


class TestContract(unittest.TestCase):
    def test_mlit_pages(self):
        for code in ("82", "83", "89", "90"):
            with self.subTest(region=code):
                result = parse_mlit_list_page(
                    fixture("mlit", f"list_{code}.html"), code, FETCHED_AT
                )
                self.assertEqual([f.to_dict() for f in result.failures], [])
                self.assertEqual(
                    [d.to_dict() for d in result.drafts],
                    expected(f"mlit_{code}.json"),
                )

    def test_nexco_items(self):
        items = parse_nexco_rss(fixture("nexco", "traffic.xml"))
        self.assertEqual([i.to_dict() for i in items], expected("nexco_items.json"))

    def test_nexco_drafts(self):
        items = parse_nexco_rss(fixture("nexco", "traffic.xml"))
        drafts = [
            d
            for d in (nexco_item_to_draft(i, FETCHED_AT) for i in items)
            if d is not None
        ]
        self.assertEqual(
            [d.to_dict() for d in drafts], expected("nexco_rss.json")
        )


if __name__ == "__main__":
    unittest.main()
