import numpy as np
from engine import DCFInput, capm_wacc, multiple_value, percentile_rank


def consensus_growth(d):
    """前瞻增速：最近财年营收 → 分析师预期的最后一个预测年(最多3年)，年化。
    返回 (增速, 年数, 最少分析师数)；覆盖不足3位、数据缺失或异常时返回 None。"""
    c = [x for x in (d.get("consensus") or []) if x.get("rev") and x["rev"] > 0][:3]
    rev0 = (d.get("rev_hist") or [None])[0]
    if not c or not rev0 or rev0 <= 0 or not d.get("fiscal_date"):
        return None
    if min(x.get("n") or 0 for x in c) < 3:
        return None
    yrs = int(c[-1]["date"][:4]) - int(d["fiscal_date"][:4])
    ratio = c[-1]["rev"] / rev0
    if yrs < 1 or not 0.3 < ratio < 5:
        return None
    return ratio ** (1 / yrs) - 1, yrs, min(x["n"] for x in c)


def build(d, *, rf, erp, kd=0.05, extra=0.0, fx=1.0, ads=1.0, g1=None, g_term=0.025,
          wacc=None, beta=None, base="last", fcf_override=None):
    """由原始财务数据组装 DCF 输入。fx: 财报币种→USD；ads: 每 ADS 对应普通股数。"""
    fcf_hist = [x * fx for x in d["fcf_hist"]]
    rev = d["rev_hist"]
    cagr = (rev[0] / rev[-1]) ** (1 / (len(rev) - 1)) - 1 if len(rev) > 1 and rev[-1] > 0 else 0.08
    cg = consensus_growth(d)
    g1_auto = max(0.0, min(cg[0] if cg else cagr, 0.25))
    mcap = d["mcap"] or d["price"] * d["shares"]
    wacc_auto = capm_wacc(rf, beta or d["beta"], erp, mcap, d["debt"] * fx, kd) + extra
    if fcf_override is not None:
        fcf0 = fcf_override
    elif base == "avg3":
        fcf0 = sum(fcf_hist[:3]) / len(fcf_hist[:3])
    else:
        fcf0 = fcf_hist[0]
    w = wacc if wacc is not None else max(wacc_auto, g_term + 0.02)
    p = DCFInput(fcf0=fcf0, g1=g1 if g1 is not None else g1_auto, g_term=g_term, wacc=w,
                 net_debt=(d["debt"] - d["cash"]) * fx, shares=d["shares"] / ads)
    return p, {"cagr": cagr, "g_cons": cg, "g_src": "分析师一致预期" if cg else "历史营收CAGR", "g1_auto": g1_auto, "wacc_auto": wacc_auto, "fcf_hist": fcf_hist}


def relative_table(d, fx=1.0, ads=1.0):
    """相对估值：当前倍数 vs 自身近5年年报倍数（分位 + 25/50/75 分位反推价值）。"""
    sh = d["shares"] / ads
    price = d["price"]
    eps = d["eps"] * fx * ads if d.get("eps") is not None else None
    ebitda = (d.get("ebitda") or 0) * fx
    fcf_rep = d["fcf_reported"][0] * fx
    net_debt = (d["debt"] - d["cash"]) * fx
    ev = price * sh + net_debt
    specs = [
        ("pe", "市盈率 P/E", d.get("hist_pe", []), price / eps if eps and eps > 0 else None),
        ("ev_ebitda", "EV/EBITDA", d.get("hist_ev_ebitda", []), ev / ebitda if ebitda > 0 else None),
        ("p_fcf", "市现率 P/FCF", d.get("hist_p_fcf", []), price * sh / fcf_rep if fcf_rep > 0 else None),
    ]
    rows = []
    for kind, label, hist, cur in specs:
        if len(hist) < 3 or cur is None:
            continue
        q = np.percentile(hist, [25, 50, 75])
        vals = [multiple_value(kind, m, eps, ebitda, fcf_rep / sh, net_debt, sh) for m in q]
        if any(v is None for v in vals):
            continue
        rows.append({"方法": label, "当前倍数": cur, "历史中位": q[1], "当前所处分位%": percentile_rank(hist, cur),
                     "低(25分位)": vals[0], "中(中位)": vals[1], "高(75分位)": vals[2]})
    return rows


def quality_flags(d, p, r, fcf_hist):
    """数据/模型质量提示，返回文字列表。"""
    f = []
    if d.get("sector") in ("Financial Services", "Financials"):
        f.append("金融类公司现金流口径特殊，DCF 不适用，建议用 P/B–ROE 等方法。")
    if p.fcf0 <= 0:
        f.append("基期自由现金流 ≤ 0，DCF 不可靠，请手动输入正常化现金流。")
    neg = sum(x <= 0 for x in fcf_hist)
    if neg:
        f.append(f"近 {len(fcf_hist)} 年有 {neg} 年自由现金流为负（已扣 SBC），现金流不稳定。")
    pos = [x for x in fcf_hist if x > 0]
    if len(pos) >= 3 and np.std(pos) / np.mean(pos) > 0.4:
        f.append("自由现金流波动较大（变异系数 > 40%），建议改用「近3年平均」或手动正常化。")
    if r["tv_share"] > 0.75:
        f.append(f"终值占企业价值 {r['tv_share']*100:.0f}%，结果高度依赖永续假设。")
    if p.g1 > 0.25:
        f.append("高增长期增速 > 25%，请确认是否可持续 5 年。")
    return f
