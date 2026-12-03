"""aegis-lib-road-closure (Python 版): 道路通行止めの取り込みライブラリ。

Node 版 aegis-lib-road-closure の Python 移植。公開 API は
Node 版の index.ts (types / convert / source の全公開) と
揃え、同一フィクスチャに対する出力の一致を契約テストで
固定している。
"""

from .convert import (
    MLIT_BASE_URL,
    MLIT_REGIONS,
    NEXCO_ADMINISTRATOR,
    NEXCO_RSS_URL,
    PREFECTURES,
    MlitFailure,
    MlitParseResult,
    NexcoRssItem,
    build_road_closure_key,
    categorize_mlit_cause,
    categorize_nexco_title,
    is_nexco_closure_title,
    mlit_date_time,
    mlit_list_url,
    nexco_item_to_draft,
    normalize_key_part,
    normalize_text,
    parse_mlit_list_page,
    parse_nexco_rss,
    parse_nexco_title,
    rfc822_to_jst_iso,
    strip_tags,
)
from .source import (
    RoadClosureFailure,
    RoadClosureSnapshot,
    RoadClosureSource,
    RoadClosureSourceError,
    fetch_road_closure_snapshot,
)
from .types import RoadClosureDraft, RoadClosureEvent

__all__ = [
    "MLIT_BASE_URL",
    "MLIT_REGIONS",
    "NEXCO_ADMINISTRATOR",
    "NEXCO_RSS_URL",
    "PREFECTURES",
    "MlitFailure",
    "MlitParseResult",
    "NexcoRssItem",
    "RoadClosureDraft",
    "RoadClosureEvent",
    "RoadClosureFailure",
    "RoadClosureSnapshot",
    "RoadClosureSource",
    "RoadClosureSourceError",
    "build_road_closure_key",
    "categorize_mlit_cause",
    "categorize_nexco_title",
    "fetch_road_closure_snapshot",
    "is_nexco_closure_title",
    "mlit_date_time",
    "mlit_list_url",
    "nexco_item_to_draft",
    "normalize_key_part",
    "normalize_text",
    "parse_mlit_list_page",
    "parse_nexco_rss",
    "parse_nexco_title",
    "rfc822_to_jst_iso",
    "strip_tags",
]

__version__ = "0.1.0"
