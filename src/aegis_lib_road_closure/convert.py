"""道路通行止めの変換 (Python 版)。

Node 版 aegis-lib-road-closure の convert.ts の移植。変換は
純粋関数として実装し、共有フィクスチャに対する出力が
Node 版の期待値 JSON と完全一致することを契約テストで
固定する (SPLIT-PLAN §7.2)。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape

from .types import RoadClosureDraft

# ------------------------------------------
# 📍 出典の定数
# ------------------------------------------

# 🏛️ 国土交通省「道路情報提供システム」 (政府標準利用規約。
# 出典明記で再利用可)
MLIT_BASE_URL = "https://www.road-info-prvs.mlit.go.jp/roadinfo/pc"

# 🗾 地域コード (サイト側の整備局コード 81〜90) と地域名
MLIT_REGIONS: tuple[tuple[str, str], ...] = (
    ("81", "北海道地方"),
    ("82", "東北地方"),
    ("83", "関東甲信地方"),
    ("84", "北陸地方"),
    ("85", "中部地方"),
    ("86", "近畿地方"),
    ("87", "中国地方"),
    ("88", "四国地方"),
    ("89", "九州地方"),
    ("90", "沖縄地方"),
)


def mlit_list_url(region_code: str) -> str:
    """地域別「現在の通行規制」一覧ページの URL。"""
    return f"{MLIT_BASE_URL}/pcTukokiseiList_{region_code}_1.html"


# 🗾 都道府県名 (JIS X 0401 のコード順)
PREFECTURES: tuple[str, ...] = (
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県",
    "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県",
    "奈良県", "和歌山県", "鳥取県", "島根県", "岡山県", "広島県", "山口県",
    "徳島県", "香川県", "愛媛県", "高知県", "福岡県", "佐賀県", "長崎県",
    "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
)

# 📡 NEXCO東日本 (ドラぷら) 「道路交通情報」のお知らせ RSS
NEXCO_RSS_URL = "https://www.driveplaza.com/cms/news/traffic.xml"
NEXCO_ADMINISTRATOR = "NEXCO東日本"

# ------------------------------------------
# 🧹 テキスト整形 (Node 版と一致させる)
# ------------------------------------------


def normalize_text(text: str) -> str:
    """空白の正規化 (連続空白を半角空白1つへ畳み前後を落とす)。"""
    return re.sub(r"\s+", " ", unescape(text)).strip()


def strip_tags(html_text: str) -> str:
    """タグを取り除いてテキストだけにする。"""
    return re.sub(r"<[^>]*>", "", html_text)


# ------------------------------------------
# 🗝️ 同一視キー
# ------------------------------------------


def normalize_key_part(text: str) -> str:
    """キー部品の正規化 (空白除去・区間接続符の「～」統一)。"""
    t = normalize_text(text)
    t = re.sub(r"[ 　]", "", t)
    t = t.replace("⇔", "～").replace("⇒", "～").replace("→", "～")
    return t.replace("〜", "～")


def build_road_closure_key(administrator: str, road_name: str, section: str) -> str:
    """同一視キー "road-closure:<管理者>:<路線>:<区間>"。"""
    return ":".join(
        [
            "road-closure",
            normalize_key_part(administrator),
            normalize_key_part(road_name),
            normalize_key_part(section),
        ]
    )

# ------------------------------------------
# 📌 原因 → 分類の導出 (Node 版と同一の決定規則)
# ------------------------------------------

_WEATHER_DISASTER_WORDS = (
    "災害", "積雪", "雪", "凍結", "気象", "土砂", "落石", "倒木",
    "冠水", "土石流", "地震", "強風", "大雨", "豪雨", "雨", "風",
    "波", "津波", "雪崩", "損壊", "陥没", "崩壊", "流出", "火災",
)


def categorize_mlit_cause(cause_text: str) -> str:
    """MLIT の規制原因表記 → 分類。"""
    t = cause_text
    if "事故" in t:
        return "accident"
    if "落下" in t:
        return "debris"
    if "故障車" in t:
        return "vehicle"
    if "緊急" in t:
        return "emergency-work"
    if "復旧" in t and ("工事" in t or "作業" in t):
        return "emergency-work"
    if "災害" in t and ("工事" in t or "作業" in t):
        return "emergency-work"
    if any(w in t for w in _WEATHER_DISASTER_WORDS):
        return "weather-disaster"
    if "工事" in t or "作業" in t:
        return "planned-work"
    return "other"


def categorize_nexco_title(title: str) -> tuple[str, str]:
    """NEXCO 発表タイトル → (分類, 根拠表記)。"""
    rules: tuple[tuple[tuple[str, ...], str], ...] = (
        (("事故",), "accident"),
        (("落下",), "debris"),
        (("故障車",), "vehicle"),
        (("緊急工事", "緊急作業", "復旧工事"), "emergency-work"),
        (
            ("大雪", "雪", "大雨", "降雨", "雨", "強風", "台風", "災害", "地震"),
            "weather-disaster",
        ),
        (("工事", "作業"), "planned-work"),
        (("緊急",), "emergency-work"),
    )
    for words, category in rules:
        for word in words:
            if word in title:
                return category, word
    return "other", "通行止め"


# ------------------------------------------
# 🕐 日時の整形
# ------------------------------------------

_JST = timezone(timedelta(hours=9))


def mlit_date_time(date_text: str, time_text: str) -> str | None:
    """MLIT 一覧の日付+時刻 → ISO 8601 JST。読めない日付は None。"""
    d = re.match(r"^(\d{4})/(\d{2})/(\d{2})$", date_text.strip())
    if not d:
        return None
    t = re.match(r"^(\d{2}):(\d{2})$", time_text.strip())
    hh, mm = (t.group(1), t.group(2)) if t else ("00", "00")
    return f"{d.group(1)}-{d.group(2)}-{d.group(3)}T{hh}:{mm}:00+09:00"


def rfc822_to_jst_iso(text: str) -> str | None:
    """RSS の pubDate (RFC 822) → ISO 8601 JST。読めなければ None。"""
    try:
        dt = parsedate_to_datetime(text.strip())
    except (TypeError, ValueError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    jst = dt.astimezone(_JST)
    return jst.strftime("%Y-%m-%dT%H:%M:%S+09:00")

# ------------------------------------------
# 🏛️ MLIT 一覧ページの解析 (Node 版 parseMlitListPage の移植)
# ------------------------------------------


@dataclass
class MlitFailure:
    """都道府県単位の解析失敗。"""

    scope: str
    message: str

    def to_dict(self) -> dict:
        return {"scope": self.scope, "message": self.message}


@dataclass
class MlitParseResult:
    drafts: list[RoadClosureDraft] = field(default_factory=list)
    failures: list[MlitFailure] = field(default_factory=list)


_TBODY_RE = re.compile(
    r'<tbody id="(kousoku|kokudo|todofuken)Table(Toki)?(\d{2})">(.*?)</tbody>',
    re.S,
)
_TR_BLOCK_RE = re.compile(
    r'<tr class="(roadClosed|other|noRoadClosed)[^"]*">.*?</tr>', re.S
)
_STRFULL_RE = re.compile(r'<span[^>]*class="[^"]*strFull[^"]*"[^>]*>(.*?)</span>', re.S)

_ROAD_CLASS_BY_GROUP = {
    "kousoku": "expressway",
    "kokudo": "national",
    "todofuken": "prefectural",
}

_ADMINISTRATOR_BY_GROUP = {
    "kousoku": "国土交通省（高速道路）",
    "kokudo": "国土交通省",
}


def _cell_text(row_html: str, cell_class: str) -> str | None:
    """セル (td.smt_udN) のテキスト。全文 span.strFull があれば優先。"""
    m = re.search(
        r'<td[^>]*class="[^"]*' + cell_class + r'[^"]*"[^>]*>(.*?)</td>',
        row_html,
        re.S,
    )
    if not m:
        return None
    full = _STRFULL_RE.search(m.group(1))
    return normalize_text(strip_tags(full.group(1) if full else m.group(1)))


def _cell_texts(row_html: str, cell_class: str) -> list[str]:
    out: list[str] = []
    for m in re.finditer(
        r'<td[^>]*class="[^"]*' + cell_class + r'[^"]*"[^>]*>(.*?)</td>',
        row_html,
        re.S,
    ):
        full = _STRFULL_RE.search(m.group(1))
        out.append(normalize_text(strip_tags(full.group(1) if full else m.group(1))))
    return out


def _strip_point_prefix(text: str | None, prefix: str) -> str | None:
    if text is None:
        return None
    t = text[len(prefix):] if text.startswith(prefix) else text
    t = t.strip()
    return t if t != "" else None


def parse_mlit_list_page(
    html_text: str, region_code: str, fetched_at: str
) -> MlitParseResult:
    """地域別一覧ページ1枚 → 通行止めの下書き群。"""
    result = MlitParseResult()
    source_url = mlit_list_url(region_code)
    for m in _TBODY_RE.finditer(html_text):
        group, toki, pref_code, body = m.groups()
        pref_index = int(pref_code) - 1
        if not (0 <= pref_index < len(PREFECTURES)):
            result.failures.append(
                MlitFailure(
                    scope=f"mlit:{region_code}/{pref_code}",
                    message=f"未知の都道府県コードです: {pref_code}",
                )
            )
            continue
        prefecture = PREFECTURES[pref_index]
        try:
            result.drafts.extend(
                _parse_mlit_table(
                    body,
                    group=group,
                    winter=toki == "Toki",
                    prefecture=prefecture,
                    source_url=source_url,
                    fetched_at=fetched_at,
                )
            )
        except Exception as e:  # 都道府県単位で分離する
            result.failures.append(
                MlitFailure(scope=f"mlit:{prefecture}", message=str(e))
            )
    return result


def _parse_mlit_table(
    body: str,
    *,
    group: str,
    winter: bool,
    prefecture: str,
    source_url: str,
    fetched_at: str,
) -> list[RoadClosureDraft]:
    blocks = [(m.group(1), m.group(0)) for m in _TR_BLOCK_RE.finditer(body)]
    drafts: list[RoadClosureDraft] = []
    for i, (kind, block_html) in enumerate(blocks):
        if kind != "roadClosed":
            continue
        if "tukoKiseiDetail" not in block_html:
            continue
        chunk = block_html
        if i + 1 < len(blocks) and "tukoKiseiDetail" not in blocks[i + 1][1]:
            chunk = block_html + blocks[i + 1][1]
        draft = _parse_mlit_row(
            chunk,
            group=group,
            winter=winter,
            prefecture=prefecture,
            source_url=source_url,
            fetched_at=fetched_at,
        )
        if draft is not None:
            drafts.append(draft)
    return drafts


def _parse_mlit_row(
    chunk: str,
    *,
    group: str,
    winter: bool,
    prefecture: str,
    source_url: str,
    fetched_at: str,
) -> RoadClosureDraft | None:
    road_name = _cell_text(chunk, "smt_ud2")
    if not road_name:
        return None
    section_start = _strip_point_prefix(_cell_text(chunk, "smt_ud3"), "始：")
    section_end = _strip_point_prefix(_cell_text(chunk, "smt_ud4"), "終：")
    dates = _cell_texts(chunk, "smt_ud5")
    times = _cell_texts(chunk, "smt_ud6")
    started_at = mlit_date_time(dates[0] if len(dates) > 0 else "", times[0] if len(times) > 0 else "")
    lift_planned_at = mlit_date_time(dates[1] if len(dates) > 1 else "", times[1] if len(times) > 1 else "")
    cause_text = _cell_text(chunk, "smt_ud8") or ""
    length_text = _cell_text(chunk, "smt_ud7")
    length_km: float | None = None
    if length_text:
        lm = re.match(r"^([\d.]+)", length_text)
        if lm:
            try:
                length_km = float(lm.group(1))
            except ValueError:
                length_km = None
    note = _cell_text(chunk, "smt_ud9")
    if section_start and section_end and section_start != section_end:
        section = f"{section_start}～{section_end}"
    else:
        section = section_start or section_end or ""
    if section == "":
        return None
    administrator = (
        prefecture if group == "todofuken" else _ADMINISTRATOR_BY_GROUP.get(group, "国土交通省")
    )
    return RoadClosureDraft(
        kind="road-closure",
        key=build_road_closure_key(administrator, road_name, section),
        provider="mlit",
        administrator=administrator,
        road_name=road_name,
        route_code=None,
        direction=None,
        section=section,
        section_start=section_start,
        section_end=section_end,
        category=categorize_mlit_cause(cause_text),
        cause_text=cause_text,
        status="active",
        started_at=started_at,
        lift_planned_at=lift_planned_at,
        announced_at=None,
        prefecture=prefecture,
        road_class=_ROAD_CLASS_BY_GROUP.get(group),
        winter=winter,
        length_km=length_km,
        note=note if note else None,
        title=f"{road_name} {section} 通行止（{cause_text}）",
        time=started_at if started_at is not None else fetched_at,
        source_url=source_url,
    )

# ------------------------------------------
# 📰 NEXCO東日本 発表 RSS の解析 (Node 版の移植)
# ------------------------------------------


@dataclass
class NexcoRssItem:
    title: str
    link: str
    published_at: str | None

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "link": self.link,
            "publishedAt": self.published_at,
        }


def parse_nexco_rss(xml_text: str) -> list[NexcoRssItem]:
    """RSS 2.0 の <item> を取り出す (タイトル・リンク・日付のみ)。"""
    items: list[NexcoRssItem] = []
    for m in re.finditer(r"<item>(.*?)</item>", xml_text, re.S):
        body = m.group(1)

        def pick(tag: str) -> str | None:
            mm = re.search(rf"<{tag}>(.*?)</{tag}>", body, re.S)
            if not mm:
                return None
            raw = mm.group(1).strip()
            cdata = re.match(r"^<!\[CDATA\[(.*)\]\]>$", raw, re.S)
            return normalize_text(cdata.group(1) if cdata else raw)

        title = pick("title")
        link = pick("link")
        if not title or not link:
            continue
        pub_date = pick("pubDate")
        items.append(
            NexcoRssItem(
                title=title,
                link=link,
                published_at=rfc822_to_jst_iso(pub_date) if pub_date else None,
            )
        )
    return items


def is_nexco_closure_title(title: str) -> bool:
    """イベント化する発表の条件 (解除・可能性・渋滞予測は対象外)。"""
    if "解除" in title:
        return False
    if "可能性" in title:
        return False
    if "渋滞予測" in title:
        return False
    return "通行止" in title or "閉鎖" in title


_ROAD_NAME_SUFFIXES = (
    "自動車道",
    "中央連絡道",
    "連絡道",
    "高速道路",
    "道路",
    "新道",
    "ライン",
    "バイパス",
    "道",
)

# 路線番号の括弧 【 】 (U+3010 / U+3011)
_LB = "【"
_RB = "】"


def parse_nexco_title(title: str) -> dict | None:
    """発表タイトル → 路線名・方向・区間の抽出 (取れなければ None)。"""
    rest = normalize_text(title)
    # 🧹 先頭の報数表記 (（第1報） 等) を落とす
    rest = re.sub(r"^（[^）]*報[^）]*）\s*", "", rest)
    # 🔢 路線番号 (先頭の 【…】 が対象。複合は / 連結)
    codes: list[str] = []
    m = re.match(r"^((?:" + _LB + r"[^" + _RB + r"]+" + _RB + r")+)\s*", rest)
    if m:
        codes = re.findall(_LB + r"([^" + _RB + r"]+)" + _RB, m.group(1))
        rest = rest[m.end():]
    route_code: str | None = "/".join(codes) if codes else None
    # 🔢 括弧なしの先頭路線番号 (例: "C4 首都圏中央連絡自動車道")
    if route_code is None:
        bare = re.match(r"^([A-Z]{1,2}\d{1,3}[A-Z]?)\s+", rest)
        if bare:
            route_code = bare.group(1)
            rest = rest[bare.end():]
    # 🧩 "札幌南 IC" のような空白入り IC 表記を詰める
    rest = re.sub(r"([^\s])\s+(IC|JCT|PA|SA|インターチェンジ)", r"\1\2", rest)
    # 🛣️ 路線名 = 先頭から空白・括弧までの語句
    head = re.match(r"^([^\s（]+)", rest)
    if not head:
        return None
    road_name = head.group(1)
    is_road_name = road_name.endswith(_ROAD_NAME_SUFFIXES) or re.match(
        r"^国道[0-9０-９]+号$", road_name
    )
    if not is_road_name:
        return None
    # 🧭 方向
    direction: str | None = None
    if "内・外回り" in rest:
        direction = "内・外回り"
    elif "内外回り" in rest:
        direction = "内・外回り"
    elif "両方向" in rest:
        direction = "両方向"
    elif "上り線" in rest:
        direction = "上り"
    elif "下り線" in rest:
        direction = "下り"
    elif "上下線" in rest:
        direction = "上下"
    elif "内回り" in rest:
        direction = "内回り"
    elif "外回り" in rest:
        direction = "外回り"
    else:
        going = re.search(r"(東行き|西行き|南行き|北行き)", rest)
        if going:
            direction = going.group(1)
    # 📍 区間 (IC・JCT 等の対、無ければ単独の IC 等)
    pair = re.search(
        r"([^\s（）]+?(?:IC|JCT|PA|SA|インターチェンジ))\s*(?:⇔|～|〜|⇒|→)\s*([^\s（）]+?(?:IC|JCT|PA|SA|インターチェンジ))",
        rest,
    )
    if pair:
        return {
            "roadName": road_name,
            "routeCode": route_code,
            "direction": direction,
            "section": f"{pair.group(1)}～{pair.group(2)}",
            "sectionStart": pair.group(1),
            "sectionEnd": pair.group(2),
        }
    single = re.search(r"([^\s（）]+?(?:IC|JCT|インターチェンジ))", rest)
    if single:
        return {
            "roadName": road_name,
            "routeCode": route_code,
            "direction": direction,
            "section": single.group(1),
            "sectionStart": single.group(1),
            "sectionEnd": None,
        }
    return None


def nexco_item_to_draft(item: NexcoRssItem, fetched_at: str) -> RoadClosureDraft | None:
    """RSS アイテム → 下書き (対象外・抽出不能は None)。"""
    if not is_nexco_closure_title(item.title):
        return None
    parsed = parse_nexco_title(item.title)
    if parsed is None:
        return None
    category, cause_text = categorize_nexco_title(item.title)
    return RoadClosureDraft(
        kind="road-closure",
        key=build_road_closure_key(
            NEXCO_ADMINISTRATOR, parsed["roadName"], parsed["section"]
        ),
        provider="nexco-east-rss",
        administrator=NEXCO_ADMINISTRATOR,
        road_name=parsed["roadName"],
        route_code=parsed["routeCode"],
        direction=parsed["direction"],
        section=parsed["section"],
        section_start=parsed["sectionStart"],
        section_end=parsed["sectionEnd"],
        category=category,
        cause_text=cause_text,
        status="active",
        started_at=None,
        lift_planned_at=None,
        announced_at=item.published_at,
        prefecture=None,
        road_class="expressway",
        winter=False,
        length_km=None,
        note=None,
        title=item.title,
        time=item.published_at if item.published_at is not None else fetched_at,
        source_url=item.link,
    )
