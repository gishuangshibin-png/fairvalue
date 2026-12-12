"""界面层：金融配色、卡片、等宽数字、吸顶估值条、手机适配、隐藏平台痕迹。
配色规则：品牌蓝=交互；绿=低估/安全边际/上涨；红=高估/下跌；其余不用大面积红色。"""
import streamlit as st

CSS = """<style>
/* 颜色随浅色/深色模式自适应（跟随系统），避免「深色卡片 + 深色文字」看不清 */
:root{--page:#FFFFFF;--card:rgba(100,116,139,.09);--line:rgba(100,116,139,.28);--txt:#0F172A;--mut:#64748B;--blue:#2962FF;
 --gt:#047857;--rt:#B91C1C;--track:rgba(100,116,139,.22);--mid:#1D4ED8;--pxc:#0F172A}
@media (prefers-color-scheme:dark){:root{--page:#0E1117;--card:rgba(148,163,184,.10);--line:rgba(148,163,184,.24);--txt:#E6EDF3;
 --mut:#9AA4B2;--gt:#34D399;--rt:#F87171;--track:rgba(255,255,255,.12);--mid:#93C5FD;--pxc:#FFFFFF}}
/* 隐藏平台痕迹（保留左上角侧边栏按钮） */
#MainMenu,footer,[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"],.stDeployButton,[class*="viewerBadge"],[class*="StatusWidget"]{display:none!important;visibility:hidden!important}
header[data-testid="stHeader"]{background:var(--page)!important;height:2.5rem!important}   /* 不透明：滚动内容不会从吸顶条上方的缝里透出来 */
[data-testid="stElementContainer"]:has(style){display:none!important}
.block-container,[data-testid="stMainBlockContainer"]{padding-top:3.4rem!important;max-width:1100px}   /* 必须大于顶栏高度(2.5rem)，否则标题被顶栏盖住 */
h1{padding:0 0 .3rem!important;font-size:1.55rem!important;line-height:1.25!important}
.stApp,.stApp *{font-variant-numeric:tabular-nums}
/* 卡片：半透明中性底，文字继承页面颜色 */
[data-testid="stMetric"],[data-testid="stExpander"]{background:var(--card)!important;border:1px solid var(--line)!important;border-radius:12px!important}
[data-testid="stExpander"] details{border:0!important;background:transparent!important}
[data-testid="stMetric"]{padding:.7rem .9rem}
[data-testid="stTabs"] [role="tablist"]{border-bottom:1px solid var(--line)}
/* 品牌蓝（即使未部署 config.toml 主题也生效） */
[data-baseweb="tab-highlight"]{background-color:var(--blue)!important}
button[role="tab"][aria-selected="true"],button[role="tab"][aria-selected="true"] p{color:var(--blue)!important}
button[data-testid="stBaseButton-segmented_controlActive"]{background:rgba(41,98,255,.12)!important;border-color:var(--blue)!important;color:var(--blue)!important}
button[data-testid="stBaseButton-segmented_controlActive"] p{color:var(--blue)!important}
[data-baseweb="input"]:focus-within,[data-baseweb="base-input"]:focus-within{border-color:var(--blue)!important}
[data-testid="stBaseButton-secondary"]:hover{border-color:var(--blue)!important;color:var(--blue)!important}
button[data-testid="stBaseButton-pillsActive"]{background:rgba(41,98,255,.12)!important;border-color:var(--blue)!important;color:var(--blue)!important}
button[data-testid="stBaseButton-pillsActive"] p{color:var(--blue)!important}
.sv-note{font-size:.74rem;color:var(--mut);margin:-.4rem 0 .6rem}
/* 图表坐标轴/标注文字跟随主题色（热力图格内文字保持自动对比色） */
[data-testid="stPlotlyChart"] :is(.xtick,.ytick,.xtitle,.ytitle,.g-xtitle,.g-ytitle) text,
[data-testid="stPlotlyChart"] .infolayer .annotation text{fill:var(--txt)!important}
/* 吸顶估值条：外层用页面底色遮住下方滚动内容，卡片本身半透明 */
div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .sv-anchor),
div[data-testid="stLayoutWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"] .sv-anchor),
div[data-testid="stVerticalBlock"]:has(> .element-container .sv-anchor){position:sticky;top:2.5rem;z-index:50;background:var(--page);padding:.2rem 0 .35rem}
.sv-card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:.6rem .85rem;color:var(--txt)}
.sv-row{display:flex;justify-content:space-between;align-items:center;gap:.5rem;flex-wrap:wrap;font-size:.9rem}
.sv-row b{font-size:1.05rem}
.sv-pill{padding:.1rem .55rem;border-radius:999px;font-size:.76rem;font-weight:600}
.sv-pill.green{background:rgba(16,185,129,.16);color:var(--gt)}
.sv-pill.red{background:rgba(239,68,68,.16);color:var(--rt)}
.sv-pill.gray{background:rgba(100,116,139,.16);color:var(--mut)}
.sv-bar{position:relative;height:8px;border-radius:4px;background:var(--track);margin:.7rem 0 .25rem}
.sv-range{position:absolute;top:0;height:100%;border-radius:4px;background:linear-gradient(90deg,rgba(41,98,255,.3),rgba(41,98,255,.95))}
.sv-mid{position:absolute;top:-3px;width:2px;height:14px;background:var(--mid)}
.sv-price{position:absolute;top:-5px;width:3px;height:18px;background:var(--pxc);border-radius:2px}
.sv-scale{display:flex;justify-content:space-between;font-size:.72rem;color:var(--mut)}
@media (max-width:640px){
 .block-container,[data-testid="stMainBlockContainer"]{padding:3.4rem .75rem 5rem!important}
 h1{font-size:1.35rem!important} h2,h3{font-size:1.1rem!important}
 [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.4rem!important}
 [data-testid="stColumn"],[data-testid="column"]{min-width:calc(50% - .4rem)!important;flex:1 1 calc(50% - .4rem)!important}
 /* 只含按钮的一行（预设 / 载入删除）：等宽并排，不换行 */
 [data-testid="stHorizontalBlock"]:has(button):not(:has(input)):not(:has(select)) > [data-testid="stColumn"]{min-width:0!important;flex:1 1 0!important}
 [data-testid="stMetricValue"]{font-size:1.3rem!important}
 [data-testid="stMetricLabel"] p{font-size:.78rem!important}
 [data-testid="stButton"] button,.stButton>button{width:100%;min-height:2.7rem}
 [data-testid="stNumberInput"] input{min-height:2.7rem;font-size:1rem}
 [data-testid="stTabs"] button{padding:.4rem .6rem}
 .sv-row{font-size:.82rem} .sv-row b{font-size:.98rem}
}
</style>"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def pplot(fig, **kw):
    """静态图（手指滑过不会劫持页面滚动）；背景透明、网格半透明，文字颜色由 CSS 随主题切换。"""
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", dragmode=False, font=dict(size=11))
    if fig.layout.margin.t is None:
        fig.update_layout(margin=dict(l=8, r=8, t=30, b=8))
    fig.update_xaxes(gridcolor="rgba(128,128,128,.25)", zerolinecolor="rgba(128,128,128,.25)")
    fig.update_yaxes(gridcolor="rgba(128,128,128,.25)", zerolinecolor="rgba(128,128,128,.25)")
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
