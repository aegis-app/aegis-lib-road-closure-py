"""道路通行止めのイベント型 (Python 版)。

Node 版 aegis-lib-road-closure の types.ts の移植。属性は
snake_case とし、to_dict() で Node 版と同一の camelCase
辞書を返す (SPLIT-PLAN §7.4)。

📌 封筒 (id / source / sources / received_at / updated_at) は
ハブ側が付けるため、下書き (RoadClosureDraft) には含めない。
kind "road-closure" と経路 "mlit-road" は aegis-lib-core
v0.3.0 で語彙へ収録済み。
📌 スナップショット型: 「現在有効な通行止めの全リスト」を
毎回返し、status は常に "active"。解除の検知はハブ側の責務。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# 📌 通行止めの原因分類 (Node 版 RoadClosureCategory と同一)
RoadClosureCategory = Literal[
    "accident",
    "debris",
    "vehicle",
    "emergency-work",
    "weather-disaster",
    "planned-work",
    "other",
]

# 📌 提供元 (Node 版 RoadClosureProvider と同一)
RoadClosureProvider = Literal["mlit", "nexco-east-rss"]

# 📌 道路種別 (Node 版 RoadClass と同一)
RoadClass = Literal["expressway", "national", "prefectural"]


@dataclass
class RoadClosureDraft:
    """道路通行止めの下書き (封筒を除くイベント本体)。"""

    kind: str
    key: str
    provider: str
    administrator: str
    road_name: str
    route_code: str | None
    direction: str | None
    section: str
    section_start: str | None
    section_end: str | None
    category: str
    cause_text: str
    status: str
    started_at: str | None
    lift_planned_at: str | None
    announced_at: str | None
    prefecture: str | None
    road_class: str | None
    winter: bool
    length_km: float | None
    note: str | None
    title: str
    time: str
    source_url: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "key": self.key,
            "provider": self.provider,
            "administrator": self.administrator,
            "roadName": self.road_name,
            "routeCode": self.route_code,
            "direction": self.direction,
            "section": self.section,
            "sectionStart": self.section_start,
            "sectionEnd": self.section_end,
            "category": self.category,
            "causeText": self.cause_text,
            "status": self.status,
            "startedAt": self.started_at,
            "liftPlannedAt": self.lift_planned_at,
            "announcedAt": self.announced_at,
            "prefecture": self.prefecture,
            "roadClass": self.road_class,
            "winter": self.winter,
            "lengthKm": self.length_km,
            "note": self.note,
            "title": self.title,
            "time": self.time,
            "sourceUrl": self.source_url,
        }


# Node 版の型名に合わせた別名 (実体は下書き)
RoadClosureEvent = RoadClosureDraft
