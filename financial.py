"""金融股（银行/保险/券商）估值：合理市净率 P/B = (ROE − g) / (Ke − g)，每股价值 = P/B × 每股净资产。"""
import pandas as pd, plotly.express as px, streamlit as st
from ui import pplot

FIN = ("Financial Services", "Financials")


def justified_pb(roe, ke, g):
    return (roe - g) / (ke - g)


def value(d, rf, erp, roe=None, g=0.03, beta=None):
    eq, ni = d.get("equity"), d.get("net_income")
    if not eq or eq <= 0 or ni is None:
        return None
    roe = roe if roe is not None else max(0.03, min(ni / eq, 0.25))
    ke = rf + (beta or d["beta"]) * erp
    if ke <= g:
        return None
    return justified_pb(roe, ke, g) * eq / d["shares"]


def render(d, rf, erp, ticker):
    eq, ni = d.get("equity"), d.get("net_income")
    if not eq or eq <= 0 or ni is None:
        st.warning("缺少净资产/净利润数据，请等待后台下一次数据刷新。"); return
    price, bvps = d["price"], eq / d["shares"]
    roe0 = max(0.03, min(ni / eq, 0.25))
    ke0 = rf + d["beta"] * erp
    st.info("金融类公司的现金流难以界定，本页改用 **P/B–ROE 模型**：回报率（ROE）越高、风险越低，公司越值得溢价于净资产。")
    c1, c2, c3 = st.columns(3)
    roe = c1.number_input("可持续 ROE %", 0.0, 30.0, float(round(roe0 * 100, 1)), 0.5, key=f"fr_{ticker}",
                    help="长期能维持的净资产收益率。默认取最近一年，请结合周期调整。") / 100
    g = c2.number_input("长期增长率 %", 0.0, 5.0, 3.0, 0.1, key=f"fg_{ticker}") / 100
    ke = c3.number_input("股权成本 Ke %", 5.0, 15.0, float(min(15.0, max(5.0, round(ke0 * 100, 1)))), 0.1, key=f"fk_{ticker}",
                   help="股东要求的回报率 = 无风险利率 + Beta × 风险溢价。") / 100
    if ke <= g:
        st.error("股权成本必须大于长期增长率"); return
    pb = justified_pb(roe, ke, g)
    fv = pb * bvps
    imp_roe = g + (price / bvps) * (ke - g)
    m = st.columns(4)
    m[0].metric("当前股价", f"${price:,.2f}")
    m[1].metric("每股净资产", f"${bvps:,.2f}", f"当前 P/B {price/bvps:.2f}")
    m[2].metric("合理价值", f"${fv:,.2f}", f"{(fv/price-1)*100:+.1f}% vs 股价")
    m[3].metric("市场隐含 ROE", f"{imp_roe*100:.1f}%", help="在你设定的 Ke 与增长率下，当前股价要求公司长期达到的 ROE。")
    st.caption(f"合理 P/B = (ROE−g)/(Ke−g) = {pb:.2f}。市场隐含 ROE {imp_roe*100:.1f}% vs 你的假设 {roe*100:.1f}%：哪个更合理？")
    roes = [roe + x / 100 for x in (-4, -2, 0, 2, 4)]
    kes = [ke + x / 200 for x in (-4, -2, 0, 2, 4)]
    df = pd.DataFrame([[justified_pb(r, k, g) * bvps if k > g else float("nan") for r in roes] for k in kes],
                      index=[f"{k*100:.1f}%" for k in kes], columns=[f"{r*100:.1f}%" for r in roes])
    pplot(px.imshow(df, text_auto=".0f", aspect="auto", color_continuous_scale="Blues",
                              labels=dict(x="ROE", y="Ke", color="每股价值")), width="stretch")
    st.caption("局限：账面净资产含商誉等无形资产；银行盈利受利率与信用周期影响，ROE 请用正常化水平。免责声明：仅供教育与研究，不构成投资建议。")
