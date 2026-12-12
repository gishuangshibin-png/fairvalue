"""用模拟数据端到端跑一遍界面（不联网）。数字仅为测试用，不代表真实财务数据。"""
import os, sys
import tempfile
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("FMP_API_KEY", None)
import data, store

def mock(ticker, key, max_age_hours=24, cache_only=False):
    cur = "CNY" if ticker == "BABA" else "USD"
    neg = ticker == "BA"
    return {"schema": 2, "ticker": ticker, "name": ticker + " Inc", "sector": "Financial Services" if ticker == "JPM" else "Technology", "industry": "x",
            "price": 200.0, "beta": 1.1, "mcap": 3e12, "currency": cur, "fiscal_date": "2025-09-27",
            "fcf_hist": [-5e9, -3e9, -1e9, 2e9] if neg else [100e9, 95e9, 90e9, 85e9],
            "fcf_reported": [110e9, 105e9, 100e9, 95e9],
            "rev_hist": [400e9, 380e9, 360e9, 340e9], "eps": 6.5, "ebitda": 140e9,
            "equity": 350e9, "net_income": 55e9, "capex_hist": [12e9, 11e9, 10e9, 9e9], "da_hist": [8e9, 8e9, 7e9, 7e9], "opinc_hist": [120e9, 112e9, 105e9, 98e9], "consensus": [{"date": "2026-09-30", "rev": 430e9, "eps": 7.0, "n": 30}, {"date": "2027-09-30", "rev": 460e9, "eps": 7.6, "n": 28}, {"date": "2028-09-30", "rev": 490e9, "eps": 8.4, "n": 25}], "shares": 15e9, "debt": 100e9, "cash": 70e9,
            "hist_pe": [25, 28, 30, 33, 27], "hist_ev_ebitda": [18, 20, 22, 24, 21], "hist_p_fcf": [24, 26, 29, 31, 27]}
data.fetch = mock
data.get_rf = lambda key: 0.043

from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app.py", default_timeout=30)
at.session_state["user"] = "tester"
at.run()
assert not at.exception, at.exception
print("单股页 指标:", [m.value for m in at.metric][:4], "| 警告数:", len(at.warning))
for t in ["BA", "BABA"]:
    at.selectbox[0].set_value(t).run()
    assert not at.exception, (t, at.exception)
    print(t, "OK, 警告:", [w.value[:20] for w in at.warning][:3])
at.segmented_control[0].set_value("股票池总览").run()
assert not at.exception, at.exception
print("总览页 OK, 表格数:", len(at.dataframe))
at.segmented_control[0].set_value("单股分析").run()
at.selectbox[0].set_value("JPM").run()
assert not at.exception, at.exception
assert any("合理价值" in m.label for m in at.metric), "金融股页未渲染"
print("金融股页 OK")
at.segmented_control[0].set_value("估值状态").run()
assert not at.exception, at.exception
assert any("偏" in m.label or "适中" in m.label for m in at.metric), "状态页未渲染"
print("估值状态页 OK")
at.segmented_control[0].set_value("单股分析").run()
at.selectbox[0].set_value("AAPL").run()
src = [m for m in at.metric if m.label == "增速默认来源"]
assert src and src[0].value == "分析师一致预期", [(m.label, m.value) for m in at.metric]
assert abs(at.number_input(key="g1_AAPL").value - 7.0) < 0.05, at.number_input(key="g1_AAPL").value     # (490/400)^(1/3)-1
assert any("同行" in str(t.label) for t in at.tabs), [t.label for t in at.tabs]
print("一致预期默认增速 + 同行标签页 OK")
# 自选 / 保存 / 载入情景
at.segmented_control[0].set_value("单股分析").run()
at.selectbox[0].set_value("AAPL").run()
[b for b in at.button if "加入自选" in b.label][0].click().run()
assert store.watchlist("tester") == ["AAPL"]
at.number_input(key="g1_AAPL").set_value(15.0).run()
[b for b in at.button if b.label == "保存当前假设"][0].click().run()
assert store.scenarios("tester", "AAPL")[0]["params"]["g1"] == 15.0
at.number_input(key="g1_AAPL").set_value(5.0).run()
[b for b in at.button if b.label == "载入"][0].click().run()
assert at.number_input(key="g1_AAPL").value == 15.0, at.number_input(key="g1_AAPL").value
assert not at.exception, at.exception
print("自选/情景 OK")
at.segmented_control[0].set_value("法律声明").run()
assert not at.exception, at.exception
at.segmented_control[0].set_value("方法说明").run()
assert not at.exception, at.exception
print("全部页面通过")
