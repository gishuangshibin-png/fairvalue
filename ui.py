"""界面层：金融配色、卡片、等宽数字、吸顶估值条、手机适配、隐藏平台痕迹。
配色规则：品牌蓝=交互；绿=低估/安全边际/上涨；红=高估/下跌；其余不用大面积红色。"""
import streamlit as st

CSS = """<style>
:root{--bg:#0D1117;--card:#161B22;--line:rgba(255,255,255,.08);--blue:#3B82F6;--green:#10B981;--red:#EF4444;--mut:#8B949E}
/* 隐藏平台痕迹（保留左上角侧边栏按钮） */
#MainMenu,footer,[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"],.stDeployButton,[class*="viewerBadge"],[class*="StatusWidget"]{display:none!important;visibility:hidden!important}
header[data-testid="stHeader"]{background:transparent!important;height:2.5rem!important}
.block-container{padding-top:2.6rem;max-width:1100px}
/* 等宽数字：滑动/输入时数字不左右晃动 */
.stApp,.stApp *{font-variant-numeric:tabular-nums}
/* 卡片 */
[data-testid="stMetric"],[data-testid="stExpander"],[data-testid="stAlert"]{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:12px!important}
[data-testid="stMetric"]{padding:.7rem .9rem}
[data-testid="stTabs"] [role="tablist"]{border-bottom:1px solid var(--line)}
.sv-note{font-size:.74rem;color:var(--mut);margin:-.4rem 0 .6rem}
/* 吸顶估值条（同时作用于容器及其包裹层，兼容不同 Streamlit 版本的 DOM） */
div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .sv-anchor),
div[data-testid="stLayoutWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .sv-anchor),
div[data-testid="stVerticalBlock"]:has(> .element-container .sv-anchor){position:sticky;top:2.5rem;z-index:50;background:var(--bg);padding-bottom:.35rem}
.sv-card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:.6rem .85rem}
.sv-row{display:flex;justify-content:space-between;align-items:center;gap:.5rem;flex-wrap:wrap;font-size:.9rem}
.sv-row b{font-size:1.05rem}
.sv-pill{padding:.1rem .55rem;border-radius:999px;font-size:.76rem;font-weight:600}
.sv-pill.green{background:rgba(16,185,129,.16);color:#34D399}
.sv-pill.red{background:rgba(239,68,68,.16);color:#F87171}
.sv-pill.gray{background:rgba(139,148,158,.18);color:#C9D1D9}
.sv-bar{position:relative;height:8px;border-radius:4px;background:rgba(255,255,255,.08);margin:.7rem 0 .25rem}
.sv-range{position:absolute;top:0;height:100%;border-radius:4px;background:linear-gradient(90deg,rgba(59,130,246,.3),rgba(59,130,246,.95))}
.sv-mid{position:absolute;top:-3px;width:2px;height:14px;background:#93C5FD}
.sv-price{position:absolute;top:-5px;width:3px;height:18px;background:#fff;border-radius:2px}
.sv-scale{display:flex;justify-content:space-between;font-size:.72rem;color:var(--mut)}
@media (max-width:640px){
 .block-container{padding:2.6rem .75rem 4rem}
 h1{font-size:1.4rem!important} h2,h3{font-size:1.1rem!important}
 [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.4rem!important}
 [data-testid="stColumn"],[data-testid="column"]{min-width:calc(50% - .4rem)!important;flex:1 1 calc(50% - .4rem)!important}
 [data-testid="stHorizontalBlock"]:has(.stButton):not(:has([data-testid="stNumberInput"])) [data-testid="stColumn"]{min-width:30%!important}
 [data-testid="stMetricValue"]{font-size:1.3rem!important}
 [data-testid="stMetricLabel"] p{font-size:.78rem!important}
 .stButton>button{width:100%;min-height:2.7rem}
 [data-testid="stNumberInput"] input{min-height:2.7rem;font-size:1rem}
 [data-testid="stTabs"] button{padding:.4rem .6rem}
 .sv-row{font-size:.82rem} .sv-row b{font-size:.98rem}
}
</style>"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def pplot(fig, **kw):
    """静态深色图：手指滑过图表时不会劫持页面滚动。"""
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      dragmode=False, margin=dict(l=8, r=8, t=30, b=8), font=dict(size=11))
    st.plotly_chart(fig, width="stretch", config={"staticPlot": True})


def valuation_card(price, base, lo, hi):
    """吸顶估值条：股价 vs DCF 基准，并用区间条标出 悲观—基准—乐观 与当前股价位置。"""
    a, b = min(lo, price) * 0.9, max(hi, price) * 1.1
    pos = lambda x: max(0.0, min(100.0, (x - a) / (b - a) * 100))
    gap = price / base - 1
    if gap <= -0.10:
        pill = ("green", f"股价低于基准 {abs(gap)*100:.0f}%")
    elif gap >= 0.10:
        pill = ("red", f"股价高于基准 {gap*100:.0f}%")
    else:
        pill = ("gray", "股价接近基准")
    return (f'<div class="sv-anchor"></div><div class="sv-card"><div class="sv-row">'
            f'<span>股价 <b>${price:,.2f}</b></span><span>DCF基准 <b>${base:,.2f}</b></span>'
            f'<span class="sv-pill {pill[0]}">{pill[1]}</span></div>'
            f'<div class="sv-bar"><div class="sv-range" style="left:{pos(lo):.1f}%;width:{pos(hi)-pos(lo):.1f}%"></div>'
            f'<div class="sv-mid" style="left:{pos(base):.1f}%"></div><div class="sv-price" style="left:{pos(price):.1f}%"></div></div>'
            f'<div class="sv-scale"><span>悲观 ${lo:,.0f}</span><span>乐观 ${hi:,.0f}</span></div></div>')
