"""取得の単体テスト (Node 版 source.test.ts の移植)。

取得関数は差し替え口 (fetch_text_fn) で偽装し、実フィクスチャ
を返す。ネットワークには出ない。
"""

import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from aegis_lib_road_closure import (
    MLIT_REGIONS,
    NEXCO_RSS_URL,
    RoadClosureSource,
    RoadClosureSourceError,
    fetch_road_closure_snapshot,
    mlit_list_url,
)

ROOT = Path(__file__).resolve().parent
FETCHED_AT = "2026-12-03T14:12:00+09:00"
REGION_NAMES = dict(MLIT_REGIONS)


def fixture(kind: str, name: str) -> str:
    return (ROOT / "fixtures" / kind / name).read_text(encoding="utf-8")


def fake_fetch_text(fail_regions: set[str] | None = None, fail_rss: bool = False):
    fail_regions = fail_regions or set()

    def fetch(url: str) -> str:
        if url == NEXCO_RSS_URL:
            if fail_rss:
                raise RuntimeError("RSS 取得失敗 (テスト)")
            return fixture("nexco", "traffic.xml")
        for code, _name in MLIT_REGIONS:
            if url == mlit_list_url(code):
                if code in fail_regions:
                    raise RuntimeError(f"地域 {code} 取得失敗 (テスト)")
                if code in ("82", "83", "89", "90"):
                    return fixture("mlit", f"list_{code}.html")
                return "<html><body></body></html>"
        raise RuntimeError(f"想定外の URL: {url}")

    return fetch


class TestSource(unittest.TestCase):
    def test_full_snapshot(self):
        snapshot = fetch_road_closure_snapshot(
            fetch_text_fn=fake_fetch_text(), fetched_at=FETCHED_AT
        )
        self.assertEqual(len(snapshot.fetched_regions), 10)
        self.assertEqual(snapshot.failures, [])
        keys = {d.key for d in snapshot.drafts}
        self.assertEqual(len(keys), len(snapshot.drafts))
        self.assertGreaterEqual(len(snapshot.drafts), 354)
        self.assertTrue(any(d.provider == "mlit" for d in snapshot.drafts))
        self.assertTrue(
            any(d.provider == "nexco-east-rss" for d in snapshot.drafts)
        )

    def test_one_region_failure_is_partial(self):
        snapshot = fetch_road_closure_snapshot(
            fetch_text_fn=fake_fetch_text(fail_regions={"82"}),
            fetched_at=FETCHED_AT,
        )
        self.assertEqual(len(snapshot.fetched_regions), 9)
        self.assertEqual(len(snapshot.failures), 1)
        self.assertEqual(snapshot.failures[0].scope, "mlit:東北地方")
        self.assertTrue(all(d.prefecture != "青森県" for d in snapshot.drafts))
        self.assertTrue(
            any(d.provider == "nexco-east-rss" for d in snapshot.drafts)
        )

    def test_rss_failure_keeps_mlit(self):
        snapshot = fetch_road_closure_snapshot(
            fetch_text_fn=fake_fetch_text(fail_rss=True), fetched_at=FETCHED_AT
        )
        self.assertEqual(len(snapshot.failures), 1)
        self.assertEqual(snapshot.failures[0].scope, "nexco-east-rss")
        self.assertTrue(all(d.provider == "mlit" for d in snapshot.drafts))

    def test_all_failures_raise(self):
        def always_fail(url: str) -> str:
            raise RuntimeError("全滅 (テスト)")

        source = RoadClosureSource(
            fetch_text_fn=always_fail, fetched_at=FETCHED_AT
        )
        with self.assertRaises(RoadClosureSourceError):
            source.fetch_snapshot()

    def test_region_subset(self):
        snapshot = fetch_road_closure_snapshot(
            fetch_text_fn=fake_fetch_text(),
            fetched_at=FETCHED_AT,
            region_codes=["90"],
            include_nexco_rss=False,
        )
        self.assertEqual(snapshot.fetched_regions, ["沖縄地方"])
        self.assertEqual(len(snapshot.drafts), 2)


if __name__ == "__main__":
    unittest.main()
