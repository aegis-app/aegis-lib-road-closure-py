"""道路通行止めの取り込み (Python 版)。

Node 版 aegis-lib-road-closure の source.ts の移植。国土交通省
「道路情報提供システム」の地域別一覧 (10ページ) と、NEXCO
東日本 (ドラぷら) の発表 RSS から、現在有効な通行止めの
スナップショットを作る。

📌 礼節ポリシー: 一覧は API ではなく公開ページのため、取得は
地域ページ10枚 + RSS 1本に限る (詳細ページの大量取得は
しない)。地域取得は同時実行数を絞り (既定3)、ハブ側の巡回
間隔は10分を想定する (DESIGN.md)
📌 部分成功の作法: 1地域・1都道府県の失敗は全体を止めない
(failures に記録)。空の一覧は正常 (通行止め無し)。全ての
取得が失敗した場合だけ RoadClosureSourceError にする
📌 既定の取得は aegis-lib-core-py の fetch_text (403 時の
curl フォールバック等は core 側の作法に従う)。ページが
大きいためタイムアウトは30秒に延ばす
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from aegis_lib_core import describe_error, fetch_text

from .convert import (
    MLIT_REGIONS,
    NEXCO_RSS_URL,
    mlit_list_url,
    nexco_item_to_draft,
    parse_mlit_list_page,
    parse_nexco_rss,
)
from .types import RoadClosureDraft

# ⏱️ 取得タイムアウト (ページが大きいため core 既定より延長)
FETCH_TIMEOUT_SECONDS = 30.0


class RoadClosureSourceError(Exception):
    """全ての取得が失敗したときの例外。"""

    def __init__(self, failures: list["RoadClosureFailure"]):
        self.failures = failures
        super().__init__(
            "道路通行止めの取得に全て失敗しました: "
            + "; ".join(f"{f.scope}: {f.message}" for f in failures)
        )


@dataclass
class RoadClosureFailure:
    """スコープ単位の失敗記録。"""

    scope: str
    message: str

    def to_dict(self) -> dict:
        return {"scope": self.scope, "message": self.message}


@dataclass
class RoadClosureSnapshot:
    """通行止めスナップショット (キーで重複排除済み)。"""

    drafts: list[RoadClosureDraft] = field(default_factory=list)
    fetched_regions: list[str] = field(default_factory=list)
    failures: list[RoadClosureFailure] = field(default_factory=list)


def _fetch_text_default(url: str) -> str:
    return fetch_text(url, label="道路情報ページ", timeout=FETCH_TIMEOUT_SECONDS)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class RoadClosureSource:
    """道路通行止めの巡回ソース。取得関数は差し替え可能。"""

    def __init__(
        self,
        *,
        concurrency: int = 3,
        region_codes: list[str] | None = None,
        include_nexco_rss: bool = True,
        fetch_text_fn: Callable[[str], str] | None = None,
        fetched_at: str | None = None,
    ):
        self._concurrency = max(1, int(concurrency))
        self._region_codes = (
            list(region_codes)
            if region_codes is not None
            else [code for code, _ in MLIT_REGIONS]
        )
        self._include_nexco_rss = include_nexco_rss
        self._fetch_text = fetch_text_fn or _fetch_text_default
        self._fetched_at = fetched_at

    def fetch_snapshot(self) -> RoadClosureSnapshot:
        fetched_at = self._fetched_at or _now_iso()
        failures: list[RoadClosureFailure] = []
        drafts_by_key: dict[str, RoadClosureDraft] = {}
        fetched_regions: list[str] = []
        region_name = dict(MLIT_REGIONS)

        def fetch_region(code: str) -> tuple[str, object]:
            name = region_name.get(code, code)
            try:
                html_text = self._fetch_text(mlit_list_url(code))
                parsed = parse_mlit_list_page(html_text, code, fetched_at)
                return code, (name, parsed)
            except Exception as e:
                return code, RoadClosureFailure(
                    scope=f"mlit:{name}", message=describe_error(e)
                )

        # 🏛️ MLIT 地域ページ (同時実行数を絞って巡回)
        with ThreadPoolExecutor(max_workers=self._concurrency) as pool:
            results = list(pool.map(fetch_region, self._region_codes))
        for _code, result in results:
            if isinstance(result, RoadClosureFailure):
                failures.append(result)
            else:
                name, parsed = result  # type: ignore[misc]
                for draft in parsed.drafts:
                    drafts_by_key.setdefault(draft.key, draft)
                failures.extend(
                    RoadClosureFailure(scope=f.scope, message=f.message)
                    for f in parsed.failures
                )
                fetched_regions.append(name)

        # 📰 NEXCO東日本 発表 RSS (補助経路。失敗しても MLIT 分は返す)
        rss_ok = False
        if self._include_nexco_rss:
            try:
                xml_text = self._fetch_text(NEXCO_RSS_URL)
                for item in parse_nexco_rss(xml_text):
                    draft = nexco_item_to_draft(item, fetched_at)
                    if draft is not None:
                        drafts_by_key.setdefault(draft.key, draft)
                rss_ok = True
            except Exception as e:
                failures.append(
                    RoadClosureFailure(
                        scope="nexco-east-rss", message=describe_error(e)
                    )
                )

        # ❌ 何も取得できなかった場合だけ例外 (部分成功は正常)
        attempted = len(self._region_codes) + (1 if self._include_nexco_rss else 0)
        succeeded = len(fetched_regions) + (1 if rss_ok else 0)
        if attempted > 0 and succeeded == 0:
            raise RoadClosureSourceError(failures)
        return RoadClosureSnapshot(
            drafts=list(drafts_by_key.values()),
            fetched_regions=fetched_regions,
            failures=failures,
        )


def fetch_road_closure_snapshot(**kwargs) -> RoadClosureSnapshot:
    """既定設定で1回だけ取得する便利関数。"""
    return RoadClosureSource(**kwargs).fetch_snapshot()
