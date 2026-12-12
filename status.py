"""估值状态页：对每只股票用多种方法分别投票（偏低/适中/偏高），再汇总成状态。
只用默认机械假设，仅供筛选关注，不构成投资建议。"""
import pandas as pd, streamlit as st
import financial
from data import fetch
from engine import scenarios
from model import build, relative_table
from tickers import TICKERS, FOREIGN

SHOW = {"偏低估": "🔽 偏低估", "适中": "➖ 适中", "偏高估": "🔼 偏高估", "分歧": "❓ 分歧", "不适用": "— 不适用"}


def vote(price, mid, thr):
    """股价相对方法中枢：低于 -thr 为「低」，高于 +thr 为「高」，其余「中」。"""
    gap = price / mid - 1
    return "低" if gap <= -thr else "高" if gap >= thr else "中"


def overall(votes):
    n, lo, hi = len(votes), votes.count("低"), votes.count("高")
    if n == 0:
        return "不适用"
    if lo and hi:
        return "分歧"
    if lo and lo * 2 >= n:
        return "偏低估"
    if hi and hi * 2 >= n:
        return "偏高估"
    return "适中"


def methods(d, rf, erp, kd):
    """返回 [(方法, 低, 中, 高)]，仅含适用的方法。"""
    out, fx, ads = [], 1.0, 1.0
    if d["currency"] != "USD":
        f = FOREIGN.get(d["ticker"], {"fx": 1.0, "ads_ratio": 1})
        fx, ads = f["fx"], f["ads_ratio"]
    rel = relative_table(d, fx, ads)
    if d.get("sector") in financial.FIN:
        eq, ni = d.get("equity"), d.get("net_income")
        if eq and eq > 0 and ni is not None:
            r0 = max(0.03, min(ni / eq, 0.25))
            lo, mid, hi = (financial.value(d, rf, erp, roe=r) for r in (r0 - 0.02, r0, r0 + 0.02))
            if None not in (lo, mid, hi):
                out.append(("P/B–ROE", lo, mid, hi))
        rel = [x for x in rel if x["方法"] == "市盈率 P/E"]
    else:
        extra = 0.02 if d["ticker"] in FOREIGN and d["ticker"] != "TSM" else 0.0
        p, _ = build(d, rf=rf, erp=erp, kd=kd, extra=extra, fx=fx, ads=ads, base="avg3")
        if p.fcf0 > 0 and p.wacc > p.g_term:
            s = scenarios(p)
            out.append(("DCF", s["悲观"], s["基准"], s["乐观"]))
    out += [(x["方法"], x["低(25分位)"], x["中(中位)"], x["高(75分位)"]) for x in rel]
    return [m for m in out if m[2] and m[2] > 0]


def assess(d, rf, erp, kd, thr=0.15):
    try:
        ms = methods(d, rf, erp, kd)
    except Exception:
        ms = []
    price = d["price"]
    rows = [{"方法": n, "低": lo, "中枢": mid, "高": hi, "股价相对中枢%": (price / mid - 1) * 100, "判定": vote(price, mid, thr)}
            for n, lo, mid, hi in ms]
    votes = [r["判定"] for r in rows]
    return {"label": overall(votes), "rows": rows, "n": len(rows),
            "lo": votes.count("低"), "mid": votes.count("中"), "hi": votes.count("高"),
            "avg_gap": sum(r["股价相对中枢%"] for r in rows) / len(rows) if rows else None}


def render_page(key, rf, erp, kd):
    st.subheader("估值状态一览")
    st.caption("每只股票用适用的几种方法（DCF / 历史倍数 / 金融股 P/B–ROE）各自判断，再汇总。**默认机械假设**，"
               "「偏低估」只表示相对这些模型偏低，不等于值得买入，请进入单股页检查假设。不构成投资建议。")
    thr = st.number_input("判定阈值 ±%", 5, 40, 15, 5, key="status_thr",
                    help="股价比某方法的估值中枢低（高）于此比例，该方法记为「低（高）」。阈值越小越敏感。") / 100
    res = {}
    for t in TICKERS:
        d = fetch(t, key, cache_only=True)
        if d:
            res[t] = (d, assess(d, rf, erp, kd, thr))
    if not res:
        st.info("数据库里还没有股票数据，等后台更新完成后再来。"); return
    cnt = {k: sum(1 for _, a in res.values() if a["label"] == k) for k in SHOW}
    cols = st.columns(4)
    for c, k in zip(cols, ["偏低估", "适中", "偏高估", "分歧"]):
        c.metric(SHOW[k], f"{cnt[k]} 只")
    pick = st.pills("筛选", ["全部"] + list(SHOW), default="全部", label_visibility="collapsed", key="status_pick") or "全部"
    rows = [{"代码": t, "状态": SHOW[a["label"]], "方法一致性": f"{a['lo']}低 / {a['mid']}中 / {a['hi']}高" + ("（仅1种）" if a["n"] == 1 else ""),
             "股价": d["price"], "中枢均值vs股价%": -a["avg_gap"] if a["avg_gap"] is not None else None, "名称": d.get("name")}
            for t, (d, a) in res.items() if pick == "全部" or a["label"] == pick]
    if rows:
        df = pd.DataFrame(rows).sort_values("中枢均值vs股价%", ascending=False, na_position="last")
        st.dataframe(df.style.format({"股价": "${:.2f}", "中枢均值vs股价%": "{:+.1f}"}, na_rep="—"), hide_index=True, width="stretch")
        st.caption("「中枢均值vs股价%」：各方法估值中枢的平均值比股价高多少（正=模型估值高于股价）。仅用于排序。")
        t = st.selectbox("查看明细", list(df["代码"]))
        det = pd.DataFrame(res[t][1]["rows"])
        if len(det):
            st.dataframe(det.style.format({"低": "${:.0f}", "中枢": "${:.0f}", "高": "${:.0f}", "股价相对中枢%": "{:+.1f}"}),
                         hide_index=True, width="stretch")
        else:
            st.info("该股票暂无适用方法（可能亏损/现金流为负，或数据待更新）。")
    else:
        st.info("没有符合该状态的股票。")
