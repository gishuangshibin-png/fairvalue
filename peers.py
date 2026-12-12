"""同行对比 + 分析师一致预期面板。
同行 = 股票池内同一板块(sector)的其他公司；用已缓存数据现算倍数，不增加 API 请求。仅作参考：板块内业务差异可能很大。"""
import numpy as np, pandas as pd, streamlit as st
import financial
from data import fetch
from engine import multiple_value, percentile_rank
from tickers import TICKERS, FOREIGN

MIN_PEERS = 4


def _fx_ads(d):
    if d.get("currency", "USD") == "USD":
        return 1.0, 1.0
    f = FOREIGN.get(d.get("ticker"), {"fx": 1.0, "ads_ratio": 1})
    return f["fx"], f["ads_ratio"]


def bases(d):
    """每 ADS/股 的基数（美元）。"""
    fx, ads = _fx_ads(d)
    sh = d["shares"] / ads
    eps = d["eps"] * fx * ads if d.get("eps") is not None else None
    ebitda = (d.get("ebitda") or 0) * fx
    fcf = d["fcf_reported"][0] * fx
    return {"sh": sh, "eps": eps, "ebitda": ebitda, "fcf": fcf, "fcf_ps": fcf / sh, "nd": (d["debt"] - d["cash"]) * fx}


def current_multiples(d):
    b, price = bases(d), d["price"]
    ev = price * b["sh"] + b["nd"]
    return {"pe": price / b["eps"] if b["eps"] and b["eps"] > 0 else None,
            "ev_ebitda": ev / b["ebitda"] if b["ebitda"] > 0 else None,
            "p_fcf": price * b["sh"] / b["fcf"] if b["fcf"] > 0 else None}


@st.cache_data(ttl=300, show_spinner=False)
def pool_snapshot():
    out = []
    for t in TICKERS:
        d = fetch(t, "", cache_only=True)
        if d:
            try:
                out.append({"代码": t, "名称": d.get("name"), "sector": d.get("sector"), **current_multiples(d)})
            except Exception:
                pass
    return out


def peer_table(d, snap, min_peers=MIN_PEERS):
    """返回 (相对同行估值行, 同行列表)。同行不足 min_peers 家的方法不显示。"""
    sec = d.get("sector")
    peers = [p for p in snap if sec and p["sector"] == sec and p["代码"] != d.get("ticker")]
    fin = sec in financial.FIN
    kinds = [("pe", "市盈率 P/E")] + ([] if fin else [("ev_ebitda", "EV/EBITDA"), ("p_fcf", "市现率 P/FCF")])
    me, b, rows = current_multiples(d), bases(d), []
    for k, label in kinds:
        vals = [p[k] for p in peers if p.get(k) and p[k] > 0]
        if len(vals) < min_peers or me[k] is None:
            continue
        q = np.percentile(vals, [25, 50, 75])
        v = [multiple_value(k, m, b["eps"], b["ebitda"], b["fcf_ps"], b["nd"], b["sh"]) for m in q]
        if None in v:
            continue
        rows.append({"方法": label + "（同行）", "当前倍数": me[k], "同行中位": q[1], "当前所处分位%": percentile_rank(vals, me[k]),
                     "低(25分位)": v[0], "中(中位)": v[1], "高(75分位)": v[2], "同行数": len(vals)})
    return rows, peers


def render(d, snap):
    rows, peers = peer_table(d, snap)
    sec = d.get("sector") or "—"
    st.caption(f"同行 = 股票池中同属「{sec}」板块的其他公司（{len(peers)} 家）。板块内业务差异可能很大（如科技板块含芯片与软件），"
               "且股票池较小，**仅作参考**。")
    if rows:
        st.dataframe(pd.DataFrame(rows).style.format({"当前倍数": "{:.1f}", "同行中位": "{:.1f}", "当前所处分位%": "{:.0f}",
                     "低(25分位)": "${:.0f}", "中(中位)": "${:.0f}", "高(75分位)": "${:.0f}"}), hide_index=True, width="stretch")
        st.caption("分位 = 当前倍数在同行中的位置（0 最便宜，100 最贵）。价值区间用同行 25/50/75 分位倍数反推。")
    else:
        st.info(f"同板块可比公司不足 {MIN_PEERS} 家，或本公司亏损/现金流为负，暂无同行估值。")
    if peers:
        me = {"代码": "★ " + d["ticker"], "名称": d.get("name"), **current_multiples(d)}
        df = pd.DataFrame([me] + [{k: p[k] for k in ("代码", "名称", "pe", "ev_ebitda", "p_fcf")} for p in peers])
        df = df.rename(columns={"pe": "P/E", "ev_ebitda": "EV/EBITDA", "p_fcf": "P/FCF"})
        st.dataframe(df.style.format({"P/E": "{:.1f}", "EV/EBITDA": "{:.1f}", "P/FCF": "{:.1f}"}, na_rep="—"), hide_index=True, width="stretch")


def consensus_panel(d, meta):
    st.markdown("**分析师一致预期**")
    c = d.get("consensus")
    cg = meta.get("g_cons")
    if not c:
        st.info("暂无分析师预期数据（数据待更新，或当前数据套餐不包含该接口）。默认增速使用历史营收 CAGR。"); return
    fx, ads = _fx_ads(d)
    b = bases(d)
    rows = [{"财年": x["date"][:4], "营收预期 十亿$": x["rev"] * fx / 1e9,
             "EPS预期 $/股": x["eps"] * fx * ads if x.get("eps") is not None else None, "分析师数": x.get("n")} for x in c]
    df = pd.DataFrame(rows)
    df["预期P/E"] = [d["price"] / e if e and e > 0 else None for e in df["EPS预期 $/股"]]
    st.dataframe(df.style.format({"营收预期 十亿$": "{:.1f}", "EPS预期 $/股": "{:.2f}", "预期P/E": "{:.1f}", "分析师数": "{:.0f}"}, na_rep="—"),
                 hide_index=True, width="stretch")
    if cg:
        st.caption(f"一致预期营收年化增速 {cg[0]*100:.1f}%（未来 {cg[1]} 年，最少 {cg[2]} 位分析师）vs 历史 CAGR {meta['cagr']*100:.1f}%。"
                   "默认增速已采用前者（上限 25%）。分析师预期常偏乐观，请自行判断。")
    else:
        st.caption("分析师覆盖不足 3 位，或预期数据异常，默认增速仍使用历史营收 CAGR。")
