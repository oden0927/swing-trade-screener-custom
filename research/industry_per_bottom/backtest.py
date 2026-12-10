"""業界PER「底から上向いた初動」シグナルの検証（手元データ版）
使い方: python research/industry_per_bottom/backtest.py [--min-hist 156] [--out DIR]
"""
import argparse, os
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "data", "raw")
ap = argparse.ArgumentParser()
ap.add_argument("--min-hist", type=int, default=156)   # 履歴の最低週数
ap.add_argument("--max-hist", type=int, default=260)
ap.add_argument("--out", default=os.path.dirname(__file__))
ap.add_argument("--tag", default="")
ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()

# ---------- 読み込み ----------
q = pd.read_parquet(f"{ROOT}/daily_quotes.parquet",
                    columns=["Date", "Code", "O", "C", "AdjO", "AdjC", "AdjFactor"])
q["Date"] = pd.to_datetime(q["Date"])
master = pd.read_parquet(f"{ROOT}/listed_master.parquet")[["Code", "S33Nm", "S17Nm"]]
fin = pd.read_parquet(f"{ROOT}/financials.parquet",
                      columns=["DiscDate", "Code", "DocType", "CurPerType", "CurFYEn", "EPS", "NCEPS"])
tpx = pd.read_parquet(f"{ROOT}/topix.parquet"); tpx["Date"] = pd.to_datetime(tpx["Date"])

# ---------- 週足（各週の最終営業日、未完了週は除外） ----------
days = pd.Series(sorted(q["Date"].unique()))
wk = days.dt.to_period("W-SUN")
last_day = days.groupby(wk).max()
first_day = days.groupby(wk).min()
if days.iloc[-1].weekday() < 4:            # 最終週が金曜まで終わっていない
    last_day, first_day = last_day.iloc[:-1], first_day.iloc[:-1]
W = list(last_day.values)                  # 週末日
NW = len(W)
print(f"週数={NW}  {pd.Timestamp(W[0]).date()} 〜 {pd.Timestamp(W[-1]).date()}  min_hist={A.min_hist}")

C = q.pivot(index="Date", columns="Code", values="C")
AC = q.pivot(index="Date", columns="Code", values="AdjC")
AO = q.pivot(index="Date", columns="Code", values="AdjO")
AF = q.pivot(index="Date", columns="Code", values="AdjFactor").fillna(1.0)
codes = C.columns

# ---------- 通期実績EPS（発表翌日から利用、分割はAdjFactorで補正） ----------
f = fin[(fin.CurPerType == "FY") & fin.DocType.str.contains("FinancialStatements")].copy()
f["eps"] = pd.to_numeric(f.EPS.replace("", np.nan), errors="coerce")
f["eps"] = f["eps"].fillna(pd.to_numeric(f.NCEPS.replace("", np.nan), errors="coerce"))
f = f.dropna(subset=["eps"])
f["avail"] = pd.to_datetime(f.DiscDate) + pd.Timedelta(days=1)
f = f.sort_values(["Code", "avail"])
cumAF = AF.cumprod()                       # 分割係数の累積
EPSd = pd.DataFrame(index=C.index, columns=codes, dtype=float)
for code, g in f.groupby("Code"):
    if code not in codes: continue
    s = g.set_index("avail")["eps"]
    s = s[~s.index.duplicated(keep="last")]
    # 各営業日時点で使える最新の実績EPSと、その発表時点の累積分割係数
    idx = C.index
    pos = s.index.searchsorted(idx, side="right") - 1
    eps = np.where(pos >= 0, s.values[np.clip(pos, 0, None)], np.nan)
    av = np.where(pos >= 0, s.index.values[np.clip(pos, 0, None)], np.datetime64("NaT", "ns"))
    ca = cumAF[code]
    # 発表日以前の累積係数（データ開始前の発表は開始日の係数=1扱い）
    base = ca.reindex(pd.DatetimeIndex(av), method="ffill").fillna(1.0).values
    EPSd[code] = eps * ca.values / base

Cw, ACw, EPSw = C.loc[W], AC.loc[W], EPSd.loc[W]
PER = Cw / EPSw
PER = PER.where((PER > 0) & (PER <= 300))

# 週次リターン（調整後終値、+100%超/-60%未満は分割とみなし0）
R = ACw.pct_change()
R = R.where((R <= 1.0) & (R >= -0.6), 0.0)
# 翌週初日の寄り付きまでの戻り（エントリー用）
nxt_first = list(first_day.values[1:]) + [pd.NaT]
ON = pd.DataFrame(index=W, columns=codes, dtype=float)
for i, d in enumerate(W):
    nd = nxt_first[i]
    if pd.isna(nd): continue
    r = AO.loc[nd] / AC.loc[d] - 1
    ON.loc[d] = r.where((r <= 1.0) & (r >= -0.6), 0.0)

tw = tpx.set_index("Date")["C"].reindex(pd.DatetimeIndex(W), method="ffill")

AXES = {"TOPIX33業種": "S33Nm", "TOPIX17業種": "S17Nm"}
mem = master.set_index("Code")

def industry_frames(col):
    grp = mem.reindex(codes)[col]
    out = {}
    for ind, cs in grp.groupby(grp):
        cs = list(cs.index)
        if ind == "その他" or len(cs) == 0: continue
        alive = Cw[cs].notna()
        per_med = PER[cs].median(axis=1, skipna=True)
        n_per = PER[cs].notna().sum(axis=1)
        n_mem = alive.sum(axis=1)
        ret = R[cs].where(alive).mean(axis=1).fillna(0.0)
        ret.iloc[0] = 0.0
        idx = (1 + ret).cumprod() * 100
        on = ON[cs].where(alive).mean(axis=1)
        out[ind] = pd.DataFrame({"per": per_med, "n_per": n_per, "n_mem": n_mem,
                                 "idx": idx, "on": on})
    return out

def pct_rank(hist, v):
    hist = hist[~np.isnan(hist)]
    return np.nan if len(hist) == 0 else (hist <= v).mean()

def evaluate(df):
    per, idx = df.per.values, df.idx.values
    ma13 = df.per.rolling(13, min_periods=13).mean().values
    ok = np.zeros(NW, bool); info = [None] * NW
    for t in range(NW):
        h0 = max(0, t - A.max_hist + 1)
        hist = per[h0:t + 1]
        if np.sum(~np.isnan(hist)) < A.min_hist or t < 25 or np.isnan(per[t]): continue
        if np.isnan(ma13[t]) or np.isnan(ma13[t - 1]): continue
        win = per[t - 25:t + 1]
        if np.all(np.isnan(win)): continue
        b = t - 25 + int(np.nanargmin(win)); m = per[b]
        low_pct = pct_rank(hist, m)
        cur_pct = pct_rank(hist, per[t])
        k = t - b
        eps_t, eps_b = idx[t] / per[t], idx[b] / m
        c1 = low_pct <= 0.20
        c2 = (per[t] / m - 1 >= 0.08) and per[t] > ma13[t] and ma13[t] > ma13[t - 1] and 2 <= k <= 13
        c3 = (idx[t] / idx[b] - 1 >= 0.05) and (eps_t / eps_b - 1 > -0.10)
        c4 = df.n_mem.iloc[t] >= 10 and df.n_per.iloc[t] >= 5
        c5 = cur_pct <= 0.50
        ok[t] = c1 and c2 and c3 and c4 and c5
        info[t] = dict(bottom_week=pd.Timestamp(W[b]).date(), weeks_from_bottom=k,
                       per_bottom=m, low_pct=low_pct, cur_pct=cur_pct,
                       per_rebound=per[t] / m - 1, idx_rebound=idx[t] / idx[b] - 1,
                       hist_weeks=int(np.sum(~np.isnan(hist))))
    sig = []
    for t in range(1, NW):
        if ok[t] and ok[t - 1] and not (t >= 2 and ok[t - 2]):
            sig.append(t)
    return sig, info

def fwd(df, t, H=13):
    """合図週tの翌週初日寄りで買い、t+H週末で売る"""
    if t + H >= NW or np.isnan(df.on.iloc[t]): return np.nan
    return df.idx.iloc[t + H] / (df.idx.iloc[t] * (1 + df.on.iloc[t])) - 1

rng = np.random.default_rng(A.seed)
sig_rows, summ_rows, rand_rows = [], [], []
for axis, col in AXES.items():
    inds = industry_frames(col)
    # 各週の全業界平均（13週先リターン）
    F = pd.DataFrame({k: [fwd(v, t) for t in range(NW)] for k, v in inds.items()}, index=W)
    bench = F.mean(axis=1)
    for ind, df in inds.items():
        sig, info = evaluate(df)
        for t in sig:
            r = fwd(df, t)
            tp13 = tw.iloc[t] / tw.iloc[t - 13] - 1 if t >= 13 and not np.isnan(tw.iloc[t - 13]) else np.nan
            rs = df.idx / tw
            rs_tr = rs.iloc[t - 4] / rs.iloc[t - 26] - 1 if t >= 26 and not np.isnan(rs.iloc[t - 26]) else np.nan
            sig_rows.append(dict(axis=axis, industry=ind, signal_week=pd.Timestamp(W[t]).date(),
                                 per_median=df.per.iloc[t], n_members=int(df.n_mem.iloc[t]),
                                 n_per=int(df.n_per.iloc[t]), **info[t],
                                 ret13=r, bench13=bench.iloc[t],
                                 excess13=r - bench.iloc[t] if not np.isnan(r) else np.nan,
                                 topix13=tp13, rs_trend_26_4=rs_tr))
    # でたらめ比較：同じ分類軸で、合図と同数の（業界, 週）を検証可能な母集団から20回抽出
    sa = [s for s in sig_rows if s["axis"] == axis and not np.isnan(s["excess13"])]
    n = len(sa)
    pool = [(k, t) for k, v in inds.items() for t in range(NW)
            if not np.isnan(F[k].iloc[t]) and v.n_mem.iloc[t] >= 10 and v.n_per.iloc[t] >= 5
            and np.sum(~np.isnan(v.per.values[max(0, t - A.max_hist + 1):t + 1])) >= A.min_hist]
    sig_mean = np.mean([s["excess13"] for s in sa]) if n else np.nan
    beats = []
    for i in range(20):
        if n == 0 or len(pool) == 0: break
        pick = rng.choice(len(pool), size=n, replace=len(pool) < n)
        rm = np.mean([F[pool[j][0]].iloc[pool[j][1]] - bench.iloc[pool[j][1]] for j in pick])
        beats.append(sig_mean > rm)
        rand_rows.append(dict(axis=axis, trial=i + 1, n=n, random_mean_excess=rm))
    summ_rows.append(dict(axis=axis, random_beat_rate=np.mean(beats) if beats else np.nan,
                          pool_size=len(pool)))

S = pd.DataFrame(sig_rows)
os.makedirs(A.out, exist_ok=True)
tag = A.tag or f"minhist{A.min_hist}"
S.to_csv(f"{A.out}/signals_{tag}.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(rand_rows).to_csv(f"{A.out}/random_{tag}.csv", index=False, encoding="utf-8-sig")

def stats(d):
    e = d["excess13"].dropna()
    return pd.Series({"回数": len(d), "検証可能": len(e),
                      "超過平均%": e.mean() * 100 if len(e) else np.nan,
                      "超過中央値%": e.median() * 100 if len(e) else np.nan,
                      "勝率%": (e > 0).mean() * 100 if len(e) else np.nan})

lines = [f"# 業界PER初動シグナル検証（{tag}）", "",
         f"- 週数 {NW}（{pd.Timestamp(W[0]).date()}〜{pd.Timestamp(W[-1]).date()}）、履歴最低 {A.min_hist} 週 / 最大 {A.max_hist} 週", ""]
if len(S) == 0:
    lines.append("**合図は0件**")
else:
    S["half"] = np.where(pd.to_datetime(S.signal_week).dt.year <= 2022, "〜2022",
                np.where(pd.to_datetime(S.signal_week).dt.year <= 2024, "2023-2024", "2025〜"))
    S["topix_regime"] = np.where(S.topix13 > 0, "TOPIX13週+", np.where(S.topix13 <= 0, "TOPIX13週−", "不明"))
    S["rs_filter"] = np.where(S.rs_trend_26_4 > 0, "RS上向き", np.where(S.rs_trend_26_4 <= 0, "RS下向き", "不明"))
    rb = pd.DataFrame(summ_rows).set_index("axis")
    t1 = S.groupby(["axis", "half"]).apply(stats, include_groups=False)
    t0 = S.groupby("axis").apply(stats, include_groups=False)
    t0["でたらめより良い割合%"] = rb["random_beat_rate"] * 100
    lines += ["## 分類軸 × 期間", t1.round(2).to_markdown(), "",
              "## 分類軸 全期間（でたらめ20回比較つき）", t0.round(2).to_markdown(), "",
              "## TOPIX13週騰落別", S.groupby(["axis", "topix_regime"]).apply(stats, include_groups=False).round(2).to_markdown(), "",
              "## 業界/TOPIX比の長期トレンド（26週前→4週前）別", S.groupby(["axis", "rs_filter"]).apply(stats, include_groups=False).round(2).to_markdown(), "",
              "## 合図一覧",
              S[["axis", "industry", "signal_week", "per_median", "cur_pct", "low_pct", "excess13", "ret13", "topix13", "rs_trend_26_4"]]
              .assign(cur_pct=lambda x: x.cur_pct * 100, low_pct=lambda x: x.low_pct * 100,
                      excess13=lambda x: x.excess13 * 100, ret13=lambda x: x.ret13 * 100,
                      topix13=lambda x: x.topix13 * 100, rs_trend_26_4=lambda x: x.rs_trend_26_4 * 100)
              .rename(columns={"cur_pct": "現PER位置%", "low_pct": "底の位置%", "excess13": "13週超過%",
                               "ret13": "13週リターン%", "topix13": "TOPIX13週%", "rs_trend_26_4": "RS長期%"})
              .round(2).to_markdown(index=False)]
open(f"{A.out}/report_{tag}.md", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
