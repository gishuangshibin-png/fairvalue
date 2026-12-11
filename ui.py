"""手机端适配：CSS + 触屏友好的图表。"""
import streamlit as st

CSS = """<style>
.block-container{padding-top:2.2rem;max-width:1100px}
@media (max-width:640px){
 .block-container{padding:2.2rem .75rem 4rem}
 h1{font-size:1.5rem!important} h2,h3{font-size:1.15rem!important}
 [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.4rem!important}
 [data-testid="stColumn"],[data-testid="column"]{min-width:calc(50% - .4rem)!important;flex:1 1 calc(50% - .4rem)!important}
 [data-testid="stHorizontalBlock"]:has([data-testid="stSlider"]) [data-testid="stColumn"],
 [data-testid="stHorizontalBlock"]:has([data-testid="stSlider"]) [data-testid="column"]{min-width:100%!important}
 [data-testid="stMetricValue"]{font-size:1.35rem!important}
 [data-testid="stMetricLabel"] p{font-size:.8rem!important}
 .stButton>button{width:100%;min-height:2.6rem}
 [data-testid="stTabs"] button{padding:.4rem .6rem}
}
</style>"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def pplot(fig, **kw):
    """静态图：手指滑过图表时不会劫持页面滚动。数值已直接标在图上。"""
    fig.update_layout(dragmode=False, margin=dict(l=8, r=8, t=30, b=8))
    st.plotly_chart(fig, width="stretch", config={"staticPlot": True})
