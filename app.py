import os, time
import store, financial, value_view, status, peers, edgar
from ui import inject, pplot, valuation_card
import pandas as pd, plotly.graph_objects as go, plotly.express as px, streamlit as st
from engine import DCFInput, dcf_value, reverse_dcf, sensitivity, scenarios, divergence
from model import build, relative_table, quality_flags
from data import fetch, get_rf, QuotaError
from tickers import TICKERS, FOREIGN

st.set_page_config(page_title="美股估值工作台", layout="wide", initial_sidebar_state="collapsed")
inject()
@st.cache_resource
def _sync_seed(mtime):
    return store.seed_if_empty()


_sync_seed(os.path.getmtime(store.SEED) if os.path.exists(store.SEED) else 0)
st.title("美股估值工作台")

# ---------------- 侧边栏 ----------------
st.markdown('<div class="sv-note">ⓘ 仅供教育研究，非投资建议 · 登录在左上角「›」</div>', unsafe_allow_html=True)
page = st.segmented_control("页面", ["单股分析", "估值状态", "股票池总览", "方法说明", "法律声明"], default="单股分析", key="nav", label_visibility="collapsed",
                format_func={"单股分析": "分析", "估值状态": "状态", "股票池总览": "总览", "方法说明": "方法", "法律声明": "声明"}.get) or "单股分析"
key = os.getenv("FMP_API_KEY", "")   # 仅后台刷新使用；普通用户无需 Key
user = st.session_state.get("user")
with st.sidebar:
    if user:
        st.success(f"已登录：{user}")
        if st.button("退出登录"):
            st.session_state.pop("user"); st.rerun()
    else:
        with st.expander("登录 / 注册（保存自选与情景）"):
            mode = st.segmented_control("方式", ["登录", "注册"], default="登录", label_visibility="collapsed", key="auth_mode") or "登录"
            u = st.text_input("用户名"); pw = st.text_input("密码（至少8位）", type="password")
            if st.button(mode):
                ok, msg = (store.login if mode == "登录" else store.register)(u, pw)
                if ok:
                    st.session_state["user"] = u; st.rerun()
                else:
                    st.error(msg)

if page == "法律声明":
    st.markdown("""
### 免责声明
本网站提供的估值模型、数据与文字仅用于**教育与研究**，不构成证券投资建议、要约或招揽。我们不是持牌投资顾问，不了解你的财务状况与风险承受能力。
估值结果依赖可调假设与第三方数据，可能存在错误、延迟或口径差异；历史表现不代表未来。投资有风险，决策与后果由你自行承担。

### 数据说明
财务数据来自第三方数据服务商，股价可能延迟（页面显示数据更新时间）。我们不保证数据的准确、完整与及时。

### 隐私说明
我们仅保存你注册时的用户名（密码经加盐哈希存储，不保存明文）、你的自选股与保存的估值情景，不出售个人数据。

### 使用条款要点
禁止爬取、转售本站数据与分析结果；禁止将本站内容用于向他人提供个性化投资建议。

*以上文本为模板，正式上线前请务必请律师审核并按实际运营主体与服务地区修改。*
""")
    st.stop()


if page == "方法说明":
    st.markdown("""
### 核心概念
- **自由现金流 FCF** = 经营现金流 − 资本开支 − 股权激励(SBC)。扣除 SBC 是把"用股票发工资"当作真实成本。
- **WACC（折现率）**：股东和债权人要求的综合回报率。股权成本 = 无风险利率 + Beta × 风险溢价（CAPM）。
- **永续增长率**：第 10 年之后公司现金流永远增长的速度，通常不应超过长期名义 GDP 增速（约 2–3%）。
- **终值**：第 10 年以后所有现金流的现值，常占企业价值 60–80%，这也是 DCF 最不稳的部分。
- **反向 DCF**：不问"值多少钱"，而问"当前股价隐含了多高的增长预期"，再自己判断合不合理。

### 模型结构
前 5 年按你设定的增速增长，第 6–10 年增速线性回落到永续增长率，之后用 Gordon 公式算终值。
企业价值 − 净债务 = 股权价值，再除以稀释后股本。

### 相对估值
把当前 P/E、EV/EBITDA、P/FCF 与**该公司自身近 5 年年报倍数**比较，给出所处分位，并用历史 25/50/75 分位倍数反推价值区间。
样本只有 5 个年度点，仅作参考；P/FCF 口径为**未扣 SBC**，与历史口径一致。

### 局限
数据来自第三方 API，可能有错误或口径差异；债务不含经营租赁；外国发行人（BABA、PDD、JD、BIDU、TSM）需核对汇率与 ADS 比例；
银行/保险等金融股不适用 DCF；周期股应使用正常化盈利。本工具不构成任何投资建议。
""")
    st.stop()

# ---------------- 全局利率参数 ----------------
rf_auto = get_rf(key)
adv = st.expander("⚙️ 参数设置（利率 / 风险 / Beta）")
rf = adv.number_input("无风险利率 %（美债10Y）", value=round((rf_auto or 0.042) * 100, 2), step=0.05,
                             help="已自动同步美债10Y收益率；同步失败则使用默认 4.2%，请手动更新。") / 100
adv.caption("利率来源：FMP 自动同步" if rf_auto else "利率来源：默认值，请手动核对")
erp = adv.number_input("股权风险溢价 %", value=4.5, step=0.1,
                              help="投资股票相对无风险资产要求的额外回报。可参考 Damodaran 网站每月更新的数值。") / 100
kd = adv.number_input("债务成本 %", value=5.0, step=0.1) / 100


def fx_ads(d, ticker):
    if d["currency"] == "USD":
        return 1.0, 1.0
    f0 = FOREIGN.get(ticker, {"fx": 1.0, "ads_ratio": 1})
    return f0["fx"], f0["ads_ratio"]


if page == "估值状态":
    status.render_page(key, rf, erp, kd)
    st.stop()

# ======================= 股票池总览 =======================
if page == "股票池总览":
    st.subheader("股票池总览（默认机械假设，仅用于筛选关注，不是结论）")
    cached = {t: fetch(t, key, cache_only=True) for t in TICKERS}
    missing = [t for t, v in cached.items() if v is None]
    c1, c2 = st.columns([1, 3])
    n = c1.number_input("本次最多拉取只数", 1, 50, 10, help="每只约消耗 5 次 API 请求，免费版每日约 250 次。")
    if key and c2.button(f"拉取未缓存的股票（还有 {len(missing)} 只）") and missing:
        bar = st.progress(0.0)
        for i, t in enumerate(missing[: int(n)]):
            try:
                fetch(t, key)
            except QuotaError as e:
                st.warning(str(e)); break
            except Exception as e:
                st.warning(f"{t} 失败：{e}")
            bar.progress((i + 1) / min(int(n), len(missing)))
        st.rerun()
    only = bool(user) and st.checkbox("只看我的自选")
    wl = set(store.watchlist(user)) if only else None
    rows = []
    for t, d in cached.items():
        if not d or (wl is not None and t not in wl):
            continue
        if d.get("sector") in financial.FIN:
            fv = financial.value(d, rf, erp)
            rows.append({"代码": t, "名称": d["name"], "股价": d["price"], "模型基准价值": fv,
                         "与股价差距%": (fv / d["price"] - 1) * 100 if fv else None, "市场隐含增速%": None,
                         "默认假设增速%": None, "折现率%": None, "备注": "P/B–ROE模型" if fv else "数据待更新"})
            continue
        fx, ads = fx_ads(d, t)
        extra = 0.02 if t in FOREIGN and t != "TSM" else 0.0
        p, meta = build(d, rf=rf, erp=erp, kd=kd, extra=extra, fx=fx, ads=ads, base="avg3")
        note = ""
        if p.fcf0 <= 0:
            note = "FCF≤0，不适用"; fv = imp = None
        else:
            r = dcf_value(p); fv = r["per_share"]; imp = reverse_dcf(p, d["price"])
            if r["tv_share"] > 0.75: note = "终值占比高"
        rows.append({"代码": t, "名称": d["name"], "股价": d["price"], "模型基准价值": fv,
                     "与股价差距%": (fv / d["price"] - 1) * 100 if fv else None,
                     "市场隐含增速%": imp * 100 if imp is not None else None,
                     "默认假设增速%": p.g1 * 100, "折现率%": p.wacc * 100, "备注": note})
    if rows:
        df = pd.DataFrame(rows).sort_values("与股价差距%", ascending=False, na_position="last")
        fmt = {"股价": "${:.2f}", "模型基准价值": "${:.2f}", "与股价差距%": "{:+.1f}",
               "市场隐含增速%": "{:.1f}", "默认假设增速%": "{:.1f}", "折现率%": "{:.1f}"}
        show = df if st.checkbox("显示全部列", value=False) else df[["代码", "股价", "模型基准价值", "与股价差距%", "市场隐含增速%", "备注"]]
        st.dataframe(show.style.format({k: v for k, v in fmt.items() if k in show.columns}, na_rep="—"),
                     width="stretch", hide_index=True)
        st.download_button("导出 CSV", df.to_csv(index=False).encode("utf-8-sig"), "pool_overview.csv")
        st.caption("默认假设：增速=近3年营收CAGR(0–25%封顶)，FCF=近3年平均(已扣SBC)，永续增长2.5%。请进入「单股分析」调整后再判断。")
    else:
        st.info("缓存里还没有股票数据，点上面的按钮拉取。")
    st.stop()

# ======================= 单股分析 =======================
ticker = st.selectbox("股票", store.available(TICKERS) or TICKERS)
try:
    d = fetch(ticker, key, cache_only=not key)
    if d is None:
        st.error("该股票数据尚未更新，请稍后再来。"); st.stop()
except QuotaError as e:
    st.error(str(e)); st.stop()
except Exception as e:
    st.error(f"数据获取失败：{e}"); st.stop()

st.subheader(f"{ticker} · {d['name']}")
st.caption(f"行业：{d.get('sector') or '—'} / {d.get('industry') or '—'} ｜ 最近财年：{d.get('fiscal_date')} ｜ 数据更新：{time.strftime('%Y-%m-%d', time.localtime(d.get('_updated', time.time())))} ｜ 财报币种：{d['currency']}")

if user:
    if ticker in store.watchlist(user):
        st.button("★ 已自选（点击移除）", on_click=store.unwatch, args=(user, ticker))
    else:
        st.button("☆ 加入自选", on_click=store.watch, args=(user, ticker))
if d.get("sector") in financial.FIN:
    financial.render(d, rf, erp, ticker)
    st.stop()
fx, ads = fx_ads(d, ticker)
if d["currency"] != "USD":
    st.warning(f"财报币种为 {d['currency']}，请核对汇率与 ADS 比例。")
    fx = adv.number_input("汇率（财报币种→美元）", value=float(fx), format="%.4f")
    ads = adv.number_input("每 ADS 对应普通股数", value=float(ads))
beta = adv.number_input("Beta", value=float(d["beta"]), step=0.05, help="股价相对大盘的波动程度，越高折现率越高。")
extra = adv.number_input("额外风险折价 %", value=2.0 if ticker in FOREIGN and ticker != "TSM" else 0.0, step=0.5,
                                help="如 VIE 结构、退市、地缘政治风险，直接加到折现率上。") / 100

sticky = st.container()   # 吸顶估值条
top = st.container()   # 估值结果放在假设输入上方，手机上无需先划过输入框
base_opt = st.segmented_control("基期自由现金流（已扣 SBC）", ["最近一年", "近3年平均", "手动输入"], default="最近一年", key=f"base_{ticker}") or "最近一年"
p0, meta = build(d, rf=rf, erp=erp, kd=kd, extra=extra, fx=fx, ads=ads, beta=beta,
                 base="avg3" if base_opt == "近3年平均" else "last")
fcf_override = None
if base_opt == "手动输入":
    fcf_override = st.number_input("基期 FCF（十亿美元）", value=round(p0.fcf0 / 1e9, 2)) * 1e9

def _preset(t, g, gt, w):
    st.session_state[f"g1_{t}"] = float(min(40.0, max(-10.0, g)))
    st.session_state[f"gt_{t}"] = float(gt)
    st.session_state[f"w_{t}"] = float(min(15.0, max(5.0, w)))


g_a, w_a = round(meta["g1_auto"] * 100, 1), round(meta["wacc_auto"] * 100, 1)
st.caption("快速设定假设（再用 ＋/－ 微调）")
pc = st.columns(3)
pc[0].button("保守", key=f"pc_{ticker}", on_click=_preset, args=(ticker, g_a - 4, 2.0, w_a + 1))
pc[1].button("基准", key=f"pb_{ticker}", on_click=_preset, args=(ticker, g_a, 2.5, w_a))
pc[2].button("乐观", key=f"po_{ticker}", on_click=_preset, args=(ticker, g_a + 4, 3.0, w_a - 1))
c1, c2, c3, c4 = st.columns(4)
g1 = c1.number_input("高增长期增速 %", -10.0, 40.0, float(round(meta["g1_auto"] * 100, 1)), 0.5,
               key=f"g1_{ticker}", help="前5年自由现金流的年增长率。默认取分析师一致预期的营收增速（可用时），否则取近3年营收CAGR，请结合你对公司的判断调整。") / 100
g_term = c2.number_input("永续增长率 %", 0.0, 4.0, 2.5, 0.1, key=f"gt_{ticker}", help="第10年后永远增长的速度，不宜超过长期经济增速。") / 100
wacc = c3.number_input("折现率 WACC %", 5.0, 15.0, float(round(meta["wacc_auto"] * 100, 1)), 0.1,
                 key=f"w_{ticker}", help="未来现金流打折的比例，越高估值越低。默认由 CAPM 自动计算。") / 100
c4.caption(f"增速来源：**{meta['g_src']}**（历史 CAGR {meta['cagr']*100:.1f}%）")
if wacc <= g_term:
    st.error("折现率必须大于永续增长率"); st.stop()

p, _ = build(d, rf=rf, erp=erp, kd=kd, extra=extra, fx=fx, ads=ads, beta=beta, g1=g1, g_term=g_term,
             wacc=wacc, base="avg3" if base_opt == "近3年平均" else "last", fcf_override=fcf_override)
price = d["price"]
dcf_ok = p.fcf0 > 0
r = dcf_value(p)
sc = scenarios(p) if dcf_ok else {}
implied = reverse_dcf(p, price) if dcf_ok else None
rel = relative_table(d, fx, ads)
snap = peers.pool_snapshot()
prow, _ = peers.peer_table(d, snap)

if dcf_ok:
    sticky.markdown(valuation_card(price, r["per_share"], sc["悲观"], sc["乐观"]), unsafe_allow_html=True)
for msg in quality_flags(d, p, r, meta["fcf_hist"]):
    top.warning(msg)

m1, m2, m3, m4 = top.columns(4)
m1.metric("当前股价", f"${price:,.2f}")
if dcf_ok:
    fv = r["per_share"]
    m2.metric("DCF 每股价值（基准）", f"${fv:,.2f}", f"{(fv/price-1)*100:+.1f}% vs 股价")
    m3.metric("DCF 区间", f"${sc['悲观']:,.0f} – ${sc['乐观']:,.0f}")
    m4.metric("市场隐含增速", f"{implied*100:.1f}%" if implied is not None else "无解",
              help="在你设定的折现率和永续增速下，当前股价对应的前5年FCF年增长率。")
    if implied is not None:
        top.caption(f"解读：当前股价相当于市场预期未来 5 年 FCF 年增长约 {implied*100:.1f}%，你的假设是 {g1*100:.1f}%。问自己：哪个更合理？")
else:
    m2.metric("DCF", "不适用")

# 模型分歧度
vals = {"DCF": r["per_share"] if dcf_ok else None}
vals.update({x["方法"]: x["中(中位)"] for x in rel + prow})
dv = divergence(vals)
if dv == dv:
    top.info(f"模型分歧度：{dv*100:.0f}%（各方法中位估值的最高与最低之差 ÷ 中位数）。"
            + ("分歧较大，说明结论对方法很敏感，需更谨慎。" if dv > 0.6 else "各方法大体接近。"))

top.caption("↓ 拖动下方「假设」滑块，上面的结果会实时变化")
t0, tv, tp, t1, t2, t3, t4 = st.tabs(["估值总览", "价值投资视角", "同行与预期", "敏感性热力图", "相对估值", "现金流预测", "数据明细"])
with tv:
    value_view.render(d, p, rf, price, fx, ticker, r["per_share"] if dcf_ok else None)
with tp:
    peers.render(d, snap)
    peers.consensus_panel(d, meta)
with t0:
    short = lambda t: t.replace("市盈率 ", "").replace("市现率 ", "").replace("（同行）", "")
    bars = []
    if dcf_ok:
        bars.append(("DCF", sc["悲观"], sc["乐观"], sc["基准"]))
    bars += [(short(x["方法"]) + " 历史", x["低(25分位)"], x["高(75分位)"], x["中(中位)"]) for x in rel]
    bars += [(short(x["方法"]) + " 同行", x["低(25分位)"], x["高(75分位)"], x["中(中位)"]) for x in prow]
    if bars:
        fig = go.Figure()
        for name, lo, hi, mid in bars:
            fig.add_trace(go.Bar(y=[f"{name}<br>${lo:,.0f}–${hi:,.0f}"], x=[hi - lo], base=[lo], orientation="h", showlegend=False,
                                 marker_color="#3B82F6", hovertemplate=f"中枢 ${mid:,.0f}<extra></extra>"))
        fig.add_vline(x=price, line_dash="dash", line_color="#F59E0B", annotation_text=f"股价 ${price:,.0f}", annotation_position="top")
        fig.update_yaxes(autorange="reversed")
        fig.update_layout(height=90 + 58 * len(bars), margin=dict(l=8, r=8, t=44, b=8))
        pplot(fig, width="stretch")
        st.caption("各方法的区间与当前股价（虚线）对照。区间重叠越多，结论越稳；差异大时回到假设本身找原因。")
with t1:
    if dcf_ok:
        gs = [g1 + x / 100 for x in range(-4, 5, 2)]
        ws = [wacc + x / 200 for x in range(-3, 4)]
        df = pd.DataFrame(sensitivity(p, gs, ws), index=[f"{w*100:.1f}%" for w in ws], columns=[f"{g*100:.0f}%" for g in gs])
        pplot(px.imshow(df, text_auto=".0f", aspect="auto", color_continuous_scale="Blues",
                                  labels=dict(x="高增长期增速", y="WACC", color="每股价值")), width="stretch")
with t2:
    if rel:
        df = pd.DataFrame(rel)
        st.dataframe(df.style.format({"当前倍数": "{:.1f}", "历史中位": "{:.1f}", "当前所处分位%": "{:.0f}",
                                       "低(25分位)": "${:.0f}", "中(中位)": "${:.0f}", "高(75分位)": "${:.0f}"}),
                     width="stretch", hide_index=True)
        st.caption("分位 = 当前倍数在该公司近5个年报倍数中的位置（0 最便宜，100 最贵）。样本仅5个点，且公司业务可能已改变，仅作参考。")
    else:
        st.info("历史倍数数据不足或基数为负（亏损/负现金流），相对估值不适用。")
with t3:
    if dcf_ok:
        st.bar_chart(pd.DataFrame({"年": range(1, 11), "预测FCF(十亿$)": [f / 1e9 for f in r["fcfs"]]}).set_index("年"))
        st.write(f"现金流现值 ${r['pv_fcf']/1e9:,.1f}B ｜ 终值现值 ${r['pv_tv']/1e9:,.1f}B ｜ 企业价值 ${r['ev']/1e9:,.1f}B ｜ 净债务 ${p.net_debt/1e9:,.1f}B")
        out = pd.DataFrame({"年": range(1, 11), "FCF": r["fcfs"]})
        st.download_button("导出预测 CSV", out.to_csv(index=False).encode("utf-8-sig"), f"{ticker}_dcf.csv")
with t4:
    edgar.render_table(d)
    st.json({k: v for k, v in d.items() if not k.startswith("hist_")} | {"hist_倍数": {k: d[k] for k in d if k.startswith("hist_")}})
    st.caption("FCF = 经营现金流 − 资本开支 − SBC；股本为稀释后加权平均；债务不含经营租赁；历史倍数来自年报。")

st.subheader("我的情景")
if not user:
    st.caption("登录后可保存当前假设，之后一键载入对比。")
else:
    def load_s(params, t):
        st.session_state[f"g1_{t}"] = float(min(40.0, max(-10.0, params["g1"])))
        st.session_state[f"gt_{t}"] = float(params["g_term"])
        st.session_state[f"w_{t}"] = float(min(15.0, max(5.0, params["wacc"])))
    nm = st.text_input("情景名称", value="我的假设", key=f"nm_{ticker}")
    if st.button("保存当前假设"):
        store.save_scenario(user, ticker, nm, {"g1": round(g1 * 100, 1), "g_term": round(g_term * 100, 1), "wacc": round(wacc * 100, 1)})
        st.success("已保存")
    for s in store.scenarios(user, ticker):
        q = s["params"]
        st.write(f"**{s['name']}**　增速 {q['g1']}% ｜ 永续 {q['g_term']}% ｜ WACC {q['wacc']}%　（{time.strftime('%m-%d', time.localtime(s['ts']))}）")
        b, c_ = st.columns(2)
        b.button("载入", key=f"ld{s['id']}", on_click=load_s, args=(q, ticker))
        c_.button("删除", key=f"dl{s['id']}", on_click=store.delete_scenario, args=(user, s["id"]))

st.divider()
st.caption("免责声明：本工具仅用于教育与研究，所有估值均基于可调假设与第三方数据，不构成任何投资建议或买卖推荐。")
