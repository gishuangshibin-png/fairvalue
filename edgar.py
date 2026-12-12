"""SEC EDGAR 第二数据源：取最近一期 10-K 的关键数字，与 FMP 数据交叉核对。
免费、一手来源；SEC 要求请求带上联系身份：设置环境变量 SEC_USER_AGENT，例如  "MyApp yourname@example.com"。
只覆盖美国本土发行人（10-K / us-gaap）；外国发行人（20-F，如 BABA、TSM）不适用。"""
import json, os, time
from datetime import date
import pandas as pd, requests, streamlit as st
import store
from tickers import FOREIGN

TAGS = {  # 指标: (候选标签, 单位)；多个标签时取「最近一期」最新的那个
    "revenue": (["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                 "RevenueFromContractWithCustomerIncludingAssessedTax"], "USD"),
    "cfo": (["NetCashProvidedByUsedInOperatingActivities"], "USD"),
    "capex": (["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], "USD"),
    "net_income": (["NetIncomeLoss", "ProfitLoss"], "USD"),
    "shares": (["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares"),
}
NAMES = {"revenue": "营收", "cfo": "经营现金流", "capex": "资本开支", "net_income": "净利润", "shares": "稀释股本"}
TOL = {"revenue": 0.03, "cfo": 0.03, "net_income": 0.03, "shares": 0.03, "capex": 0.10}   # 资本开支口径差异更大


def _days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _best_annual(entries):
    """年报(10-K)里、期间约一年的条目；同一期间被重述时取最新申报的。"""
    best = None
    for e in entries:
        if not str(e.get("form", "")).startswith("10-K") or not e.get("end"):
            continue
        if e.get("start") and not 340 <= _days(e["start"], e["end"]) <= 380:
            continue
        if best is None or (e["end"], e.get("filed", "")) > (best["end"], best.get("filed", "")):
            best = e
    return best


def annual_summary(facts):
    us = (facts.get("facts") or {}).get("us-gaap")
    if not us:
        return {"status": "na"}
    out = {"status": "ok"}
    for k, (tags, unit) in TAGS.items():
        cand = None
        for t in tags:
            e = _best_annual(us.get(t, {}).get("units", {}).get(unit) or [])
            if e and (cand is None or e["end"] > cand["end"]):
                cand = e
        if cand:
            out[k] = {"end": cand["end"], "val": cand["val"], "accn": cand.get("accn")}
    return out if len(out) > 1 else {"status": "na"}


def _get(url, http):
    r = http.get(url, headers={"User-Agent": os.getenv("SEC_USER_AGENT", "").strip()}, timeout=30)
    r.raise_for_status()
    return r.json()


def cik_for(ticker, http=requests):
    fp = os.path.join(store.DATA_DIR, "_cik.json")
    if os.path.exists(fp) and time.time() - os.path.getmtime(fp) < 7 * 86400:
        m = json.load(open(fp))
    else:
        m = {v["ticker"].upper(): int(v["cik_str"]) for v in _get("https://www.sec.gov/files/company_tickers.json", http).values()}
        json.dump(m, open(fp, "w"))
    return m.get(ticker.upper())


def safe_summary(ticker, http=requests):
    """永不抛异常：失败时返回带状态的字典，不影响主数据流程。"""
    if ticker in FOREIGN:
        return {"status": "na"}
    if not os.getenv("SEC_USER_AGENT", "").strip():
        return {"status": "no_ua"}
    try:
        cik = cik_for(ticker, http)
        if not cik:
            return {"status": "na"}
        time.sleep(0.15)                      # SEC 限制每秒 10 次请求
        s = annual_summary(_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", http))
        s["fetched"] = time.time()
        return s
    except Exception as e:
        return {"status": "error", "msg": str(e)[:100]}


def compare(d):
    """逐项比较本站数据(FMP)与 SEC 年报。返回 [{指标,本站,SEC,差异%,状态,申报号,财年}]。"""
    e = d.get("edgar")
    if not e or e.get("status") != "ok":
        return []
    cx = (d.get("capex_hist") or [None])[0]
    mine = {"revenue": (d.get("rev_hist") or [None])[0], "net_income": d.get("net_income"), "shares": d.get("shares"),
            "capex": cx, "cfo": d["fcf_reported"][0] + cx if cx is not None and d.get("fcf_reported") else None}
    rows, fm = [], d.get("fiscal_date")
    for k in TAGS:
        s = e.get(k)
        if not s or mine[k] is None or not s["val"]:
            continue
        diff = mine[k] / s["val"] - 1
        if fm and abs(_days(min(fm, s["end"]), max(fm, s["end"]))) > 10:
            status = "期间不同"
        else:
            status = "✓" if abs(diff) <= TOL[k] else "⚠"
        rows.append({"指标": NAMES[k], "key": k, "本站": mine[k], "SEC": s["val"], "差异%": diff * 100,
                     "状态": status, "申报号": s.get("accn"), "财年": s["end"]})
    return rows


def badge(d):
    e = d.get("edgar")
    if d.get("ticker") in FOREIGN or (e and e.get("status") == "na"):
        return "ⓘ SEC 核对：外国发行人（提交 20-F）或无标准年报标签，暂不适用"
    if not e:
        return "ⓘ SEC 核对：数据待更新"
    if e.get("status") == "no_ua":
        return "ⓘ SEC 核对：尚未配置访问身份，暂未核对"
    if e.get("status") == "error":
        return "ⓘ SEC 核对：暂时取不到数据"
    ok = [r for r in compare(d) if r["状态"] in ("✓", "⚠")]
    if not ok:
        return "ⓘ SEC 核对：财年期间不同或字段缺失，暂无法比较"
    bad = [r for r in ok if r["状态"] == "⚠"]
    if bad:
        return "⚠ 与 SEC 年报有差异：" + "，".join(f"{r['指标']}{r['差异%']:+.1f}%" for r in bad) + "，请谨慎使用相关结果"
    return f"✓ 关键数字与 SEC 年报一致（{len(ok)} 项，财年 {ok[0]['财年']}）"


def render_table(d):
    st.markdown("**SEC 年报核对**")
    st.caption(badge(d))
    rows = compare(d)
    if not rows:
        return
    fmt = lambda k, v: f"{v/1e6:,.0f}M" if k == "shares" else f"{v/1e9:,.2f}B"
    st.dataframe(pd.DataFrame([{"指标": r["指标"], "本站数据": fmt(r["key"], r["本站"]), "SEC 10-K": fmt(r["key"], r["SEC"]),
                                "差异%": f"{r['差异%']:+.1f}", "状态": r["状态"], "SEC 申报号": r["申报号"]} for r in rows]),
                 hide_index=True, width="stretch")
    st.caption("申报号可在 sec.gov 搜索原始文件。资本开支、净利润的口径在不同数据商间可能略有差异（如是否含少数股东、无形资产投入）。")
