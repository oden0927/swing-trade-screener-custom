# このリポジトリでの進め方

## 本人の方針（2026-12-11）
- **許可を求めずに最後まで進める。** 途中で「進めてよいですか」「どうしますか」と聞かない。進め方・保存先・次の一歩は自分で決めて進める。
- 聞いてよいのは、本当に本人しか決められないとき（候補が2つ以上あって決められない銘柄名など）だけ。
- 終わったら、何をしたか・結果・保存先をまとめて報告する。

## よく使う場所（本人の Mac）
- `/bunseki` `/update` などのコマンドは Mac の `~/.claude/commands/` にある。中身はそこを読んで従う。
- 最新の株価は Mac の `~/Documents/fundamental/総合/システム/store/prices`（Yahoo・毎日更新）。このリポジトリの `data/raw` は 2026-05-26 で止まっている。
- `store/prices` の `AdjC` は直していない（/update の注意）。分割のある期間は `AdjFactor` で自分で直す。
- `store/topix` は 2026-07-01 で止まっている。地合いは TOPIX 連動ETF（1306）の終値（`~/Documents/suingu toredo/screener-10pct/minervini/store/index_prices.parquet` の `1306.T`）で代用できる（2026-12-11 に4日で本物のTOPIXと同じ判定を確認）。
