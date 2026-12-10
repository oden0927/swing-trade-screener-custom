"""1銘柄を screener-custom の判定ロジックにかける（読むだけ）。
使い方: .venv/bin/python /tmp/swing_judge.py 36610
株価=fundamental の store/prices（AdjC は使わず AdjFactor から自分で調整）、地合い=1306.T の終値で代用"""
import sys, glob
sys.path.insert(0, "/Users/kabu/Documents/suingu toredo/screener-custom")
import pandas as pd
import config
from src.indicators import enrich_one, detect_recent_levels
from src.environment import judge_environment, judge_market_regime, evaluate_multi_timeframe
from src.patterns import evaluate as eval_patterns
from src.triggers import evaluate_triggers
from src.risk_reward import compute_risk_reward
from src.universe import passes_volume_filter
from src.screener import _evaluate_one

CODE = sys.argv[1]
STORE = "/Users/kabu/Documents/fundamental/総合/システム/store"
fs = sorted(f for f in glob.glob(STORE + "/prices/date=*.parquet") if f >= STORE + "/prices/date=20240101")
d = pd.concat([pd.read_parquet(f, filters=[("Code", "==", CODE)]) for f in fs])
d["Date"] = pd.to_datetime(d["Date"])
d = d.sort_values("Date").reset_index(drop=True)
af = d["AdjFactor"].fillna(1.0)
# 分割の日の AdjFactor はその日より前の値に掛ける
f = af[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
for a, b in [("AdjO", "O"), ("AdjH", "H"), ("AdjL", "L"), ("AdjC", "C")]:
    d[a] = d[b] * f
d["AdjVo"] = d["Vo"] / f
print("分割:", d.loc[af != 1, ["Date", "AdjFactor"]].to_dict("records"))

x = pd.read_parquet("/Users/kabu/Documents/suingu toredo/screener-10pct/minervini/store/index_prices.parquet")["1306.T"].dropna()
x.index = pd.to_datetime(x.index)
t = pd.DataFrame({"Date": x.index, "C": x.values, "O": x.values, "H": x.values, "L": x.values})
D = d.Date.max()
print("株価", d.Date.min().date(), "〜", D.date(), len(d), "行 / 1306 最新", t.Date.max().date())

e = enrich_one(d)
last = e.iloc[-1]
mr = judge_market_regime(t[t.Date <= D])
env = judge_environment(e)
print("\n地合い(1306):", mr.label, mr.notes)
print("日足:", env.label, round(env.confidence, 2), env.notes, "MA20乖離", round(env.price_vs_ma20 * 100, 1), "% PO", env.perfect_order)
print("出来高 20日平均", int(last.get("Vol_MA20", 0)), "株 / 基準", config.MIN_AVG_VOLUME, "→", passes_volume_filter(e))
m = evaluate_multi_timeframe(e)
print("月/週/日:", m["monthly"].label, m["weekly"].label, m["daily"].label, "→", m["alignment"])
p = eval_patterns(e, env)
for kind in ("matches", "bonus", "penalties"):
    for y in getattr(p, kind):
        print(kind, y.pattern_id, y.label, y.score, "|", y.book_reference)
res, sup = detect_recent_levels(e)
print("抵抗線", [round(v) for v in res], "支持線", [round(v) for v in sup])
tr = evaluate_triggers(e, res, sup)
print("トリガー", [(y.signal_type, y.description) for y in tr])
rr = compute_risk_reward(e, sup, res)
print("RR entry", rr.entry, "stop", round(rr.stop_loss, 1), rr.stop_basis, "target", round(float(rr.take_profit), 1), rr.target_basis, "RR", round(float(rr.rr_ratio), 2), "valid", bool(rr.valid))
cols = ["AdjC", "MA5", "MA20", "MA60", "MA200", f"RSI{config.RSI_PERIOD}", "MACD", "MACD_Signal", "Ichimoku_Tenkan", "Ichimoku_Kijun", "Ichimoku_SenkouA", "Ichimoku_SenkouB"]
print(e[["Date"] + [c for c in cols if c in e.columns]].tail(3).round(1).to_string())
print("26日前の終値", round(e.AdjC.iloc[-27], 1))
c = _evaluate_one(CODE, "x", "x", e, mr, D, False)
print("\n判定:", ("候補 スコア " + str(round(c.score, 1))) if c else "候補にならない")
from src.environment import EnvironmentResult
c2 = _evaluate_one(CODE, "x", "x", e, EnvironmentResult("UPTREND", 0.8, 0, 0, 0, True, "仮"), D, False)
print("仮に地合いが上昇なら:", round(c2.score, 1) if c2 else None)

print("\n過去1年の候補日（出来高の条件は外す・地合いは1306）")
px = d.set_index("Date").AdjC
rows = []
for i in range(len(d) - 250, len(d)):
    sub = d.iloc[: i + 1]
    dd = sub.Date.iloc[-1]
    r = judge_market_regime(t[t.Date <= dd])
    cc = _evaluate_one(CODE, "x", "x", enrich_one(sub), r, dd, False)
    if cc:
        a = px.iloc[i + 10] / px.iloc[i] - 1 if i + 10 < len(px) else float("nan")
        rows.append((dd.date(), round(cc.score), r.label, [y.signal_type for y in cc.triggers], round(a * 100, 1)))
for row in rows:
    print(row)
df = pd.DataFrame(rows, columns=["date", "score", "regime", "trig", "r10"])
if len(df):
    print(df.groupby("regime").r10.agg(["count", "mean", lambda s: (s > 0).sum()]).round(1))
