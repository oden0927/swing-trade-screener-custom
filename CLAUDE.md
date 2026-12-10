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

## `/bunseki` のときは、スイングトレードのスクリーナー判定も入れる（2026-12-11 本人の依頼）
- Mac の `/bunseki` の手順（`~/.claude/commands/bunseki.md`）で決算・株価・大株主の分析をしたあと、続けてこのリポジトリのスクリーナー（screener-custom）で判定する。
- やり方：Mac で `cd "/Users/kabu/Documents/suingu toredo/screener-custom" && .venv/bin/python -W ignore "/Users/kabu/Documents/suingu toredo/swing_judge.py" <5桁コード>`。
  - 株価は `store/prices`、分割は `AdjFactor` で調整、地合いは 1306 で代用。過去1年の候補日と10日後の値動きも出る。
  - Mac の screener-custom のファイルは変えない（読むだけ）。
- 書く場所：Obsidian の `銘柄分析/<コード> <銘柄名> 分析.md` の先頭に「## <日付>｜スイングトレードのスクリーナー（screener-custom）での判定」、Notion の同じ銘柄の行に子ページ1枚。
- 書く中身：結論（候補か・スコアと基準20点・除外の理由）、判定の中身の表（地合い・日足・週足/月足・本のパターン・きっかけ・リスクリワード）、移動平均・一目均衡表・支持線/抵抗線、過去1年の候補日の成績（地合い別）、見方が変わる条件。
