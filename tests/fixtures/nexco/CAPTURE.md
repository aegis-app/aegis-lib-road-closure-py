# フィクスチャの出典 (取得記録)

2026-12-03 に NEXCO東日本 (ドラぷら) の公式 RSS から実際に
取得したフィードそのもの。値を加工・合成したものは含まない。

- 取得日: 2026-12-03 (14時台 JST)
- 取得元: `https://www.driveplaza.com/cms/news/traffic.xml`
  (ドラぷら「道路交通情報」のお知らせ RSS。フィード内の
  lastBuildDate は Wed, 02 Dec 2026 13:58:01 +0900)
- 内容: 直近100件の発表 (記者発表・緊急広報)。通行止め・
  閉鎖の発表のほか、渋滞予測・開通・利用制限など対象外の
  発表も混在する実フィード
- 利用上の注意: 本 RSS は公式発表の告知フィードであり、
  交通情報そのものの再表示 (iHighway 等で禁止されている
  行為) には当たらない。リンク先は発表資料 (HTML / PDF)

`tests/fixtures/expected/nexco_items.json` はフィードの
アイテム抽出結果、`nexco_rss.json` はイベント化した下書き
(50件) で、いずれも Node 版 (aegis-lib-road-closure) の出力
そのもの。Python 版の契約テストの期待値として使う
(SPLIT-PLAN §7)。変換時の fetchedAt は
`2026-12-03T14:12:00+09:00` に固定している。
