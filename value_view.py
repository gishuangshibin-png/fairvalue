"""价值投资视角：所有者收益、保守折现、稳定性检查、安全边际。仅作信息展示，不代表任何投资人的实际做法。"""
from dataclasses import replace
import pandas as pd, streamlit as st
from engine import dcf_value

NEED = ("capex_hist", "da_hist", "opinc_hist")


def owner_earnings(d, fx=1.0):
    """所有者收益(近似) = 扣SBC后的自由现金流 + 增长性资本开支。
    维持性资本开支近似为 min(折旧摊销, 总资本开支)；其余视为增长性投入加回。最新在前；缺数据返回 None。"""
    if any(not d.get(k) for k in NEED):
        return None
    out = []
    for f, cx, da in zip(d["fcf_hist"], d["capex_hist"], d["da_hist"]):
        out.append((f + (cx - min(cx, max(da, 0)))) * fx)
    return out


def stability_checks(d):
    """返回 [(检查项, 是否通过, 说明)]。纯数字侧写，不等于护城河。"""
    rev, f, op = d["rev_hist"], d["fcf_hist"], d.get("opinc_hist") or []
    n = min(len(rev), len(f))
    rows = [("近%d年自由现金流(扣SBC)均为正" % n, all(x > 0 for x in f[:n]), f"其中 {sum(x > 0 for x in f[:n])}/{n} 年为正")]
    grow = [rev[i] > rev[i + 1] for i in range(len(rev) - 1)]
    if grow:
        rows.append(("营收逐年增长", all(grow), f"{sum(grow)}/{len(grow)} 年同比增长"))
    if op and len(op) == len(rev):
        m = [o / r for o, r in zip(op, rev) if r]
        rows.append(("经营利润率始终为正", all(x > 0 for x in m), "各年：" + " / ".join(f"{x*100:.0f}%" for x in m)))
        rows.append(("经营利润率波动 ≤ 5 个百分点", max(m) - min(m) <= 0.05, f"最高 {max(m)*100:.0f}% ，最低 {min(m)*100:.0f}%"))
    eq, ni = d.get("equity"), d.get("net_income")
    if eq and eq > 0 and ni is not None:
        rows.append(("ROE ≥ 15%", ni / eq >= 0.15, f"最近一年 ROE {ni/eq*100:.1f}%"))
    return rows


def conservative_value(p, oe0, rf, premium, g1, g_term):
    """用所有者收益 + 国债利率加固定溢价，重算 DCF。"""
    w = rf + premium
    if oe0 <= 0 or w <= g_term:
        return None
    return dcf_value(replace(p, fcf0=oe0, g1=g1, g_term=g_term, wacc=w))["per_share"]


def render(d, p, rf, price, fx, ticker, main_value=None):
    st.caption("价值投资视角：更看重现金流的稳定与安全边际。以下为简化的数字演示，**不代表任何知名投资人的实际方法**，也不构成投资建议。")
    oe = owner_earnings(d, fx)
    if oe is None:
        st.info("所需字段（折旧摊销、资本开支、经营利润）尚未入库，后台下一次刷新该股票后可用。"); return

    st.markdown("**1. 所有者收益 vs 自由现金流**")
    df = pd.DataFrame({"年度": ["最近一年", "前1年", "前2年", "前3年"][:len(oe)],
                       "FCF(扣SBC) 十亿$": [x * fx / 1e9 for x in d["fcf_hist"][:len(oe)]],
                       "所有者收益 十亿$": [x / 1e9 for x in oe]})
    st.dataframe(df.style.format({"FCF(扣SBC) 十亿$": "{:.1f}", "所有者收益 十亿$": "{:.1f}"}), hide_index=True, width="stretch")
    st.caption("所有者收益把「增长性资本开支」加回（假设维持性开支≈折旧摊销）。差距越大，说明公司越在为增长大量投入，也越依赖这个假设。")

    st.markdown("**2. 保守折现 + 安全边际**")
    oe0 = sum(oe[:3]) / len(oe[:3])
    c1, c2 = st.columns(2)
    prem = c1.number_input("国债利率之上加（%）", 0.0, 6.0, 3.0, 0.5, key=f"vp_{ticker}", help="简化的保守折现率 = 国债利率 + 此溢价。") / 100
    mos = c2.number_input("安全边际（折扣 %）", 0.0, 50.0, 30.0, 5.0, key=f"vm_{ticker}", help="在估值上再打的折扣，只展示参考价，不是买入建议。") / 100
    c3, c4 = st.columns(2)
    g1 = c3.number_input("高增长期增速（保守）%", 0.0, 15.0, float(round(min(max(p.g1, 0.0), 0.08) * 100, 1)), 0.5, key=f"vg_{ticker}") / 100
    gt = c4.number_input("永续增长率 %", 0.0, 3.0, 2.0, 0.1, key=f"vt_{ticker}") / 100
    v = conservative_value(p, oe0, rf, prem, g1, gt)
    if v is None:
        st.warning("近3年平均所有者收益 ≤ 0，或折现率 ≤ 永续增长率，无法估值。"); return
    m = st.columns(2)
    m[0].metric("保守估值", f"${v:,.2f}", f"{(v/price-1)*100:+.1f}% vs 股价")
    m[1].metric(f"打{int(mos*100)}%折扣的参考价", f"${v*(1-mos):,.2f}", "股价高于参考价" if price > v * (1 - mos) else "股价低于参考价", delta_color="off")
    if main_value:
        st.caption(f"对比：主模型 DCF 基准价值 ${main_value:,.2f}。折现率 = {rf*100:.1f}% + {prem*100:.1f}% = {(rf+prem)*100:.1f}%，基期所有者收益取近3年平均。")

    st.markdown("**3. 经营稳定性检查（数字侧写）**")
    chk = stability_checks(d)
    st.dataframe(pd.DataFrame({"检查项": [c[0] for c in chk], "结果": ["✓" if c[1] else "✗" for c in chk], "说明": [c[2] for c in chk]}),
                 hide_index=True, width="stretch")
    st.caption("这些只是财务数字的一致性，**不能衡量护城河、管理层质量或行业前景**，这些需要你自己研究。")
