# aegis-lib-road-closure-py

道路通行止めの取り込みライブラリ (Python 版)。
Node 版 `aegis-lib-road-closure` の移植で、国土交通省
「道路情報提供システム」の地域別一覧 (現在の通行止め) と、
NEXCO東日本 (ドラぷら) の発表 RSS から、現在有効な
通行止めの全リスト (スナップショット) を作る。
Aegis ハブの27番目の種別 `road-closure` の種別ライブラリ
(ハブへの組み込みは別段で行う)。

- 変換 (`convert`): MLIT 一覧 HTML (地域10ページ) の解釈と、
  NEXCO 発表 RSS のタイトル解析。Node 版と同一の決定規則で
  分類を導出する
- 巡回 (`source`): `RoadClosureSource.fetch_snapshot()` が
  下書き (RoadClosureDraft) の全件を返す。地域・都道府県
  単位の失敗は failures に記録して部分成功とし、全滅時のみ
  例外 (RoadClosureSourceError)
- 型 (`types`): `RoadClosureDraft` (属性は snake_case、
  `to_dict()` で Node 版と同一の camelCase 辞書を返す)

依存: `aegis-lib-core` (Python 版) v0.3.0 以上。それ以外は
標準ライブラリのみ。

JARTIC のデータは含まない (再表示には業務契約が必要)。
NEXCO の交通情報サイトのスクレイピングも行わない。
根拠は `DESIGN.md`。

Node 版: 兄弟リポジトリ `aegis-lib-road-closure`
(挙動の正はこちら。共有フィクスチャ + Node 版の出力を
期待値とする契約テストで一致を固定している。二言語方針は
`https://github.com/aegis-app/aegis-lib-core/blob/main/SPLIT-PLAN.md` 参照)

設計とイベントモデル: `DESIGN.md`

## 使い方

```python
from aegis_lib_road_closure import RoadClosureSource

snapshot = RoadClosureSource().fetch_snapshot()
for draft in snapshot.drafts:
    print(draft.key, draft.road_name, draft.section, draft.category)
print("失敗:", snapshot.failures)
```

## テスト

```sh
python -m unittest discover -s tests
```

フィクスチャは 2026-12-03 に実際に取得した一覧 HTML と
RSS (出典は `tests/fixtures/mlit/CAPTURE.md` と
`tests/fixtures/nexco/CAPTURE.md`)。
