from engine import *

p = DCFInput(fcf0=100, g1=0.03, g_term=0.03, wacc=0.08, net_debt=0, shares=10)
assert abs(dcf_value(p)["ev"] - 100 * 1.03 / 0.05) < 1e-6          # Gordon 校验
p2 = DCFInput(fcf0=100, g1=0.12, g_term=0.025, wacc=0.09, net_debt=50, shares=10)
px = dcf_value(p2)["per_share"]
assert abs(reverse_dcf(p2, px) - 0.12) < 1e-6                        # 反向DCF往返
s = scenarios(p2); assert s["悲观"] < s["基准"] < s["乐观"]
# V2
assert multiple_value("pe", 20, eps=5) == 100
assert multiple_value("ev_ebitda", 10, ebitda=100, net_debt=200, shares=10) == 80
assert multiple_value("pe", 20, eps=-1) is None
assert percentile_rank([10, 20, 30, 40, 50], 30) == 60.0
assert abs(divergence({"a": 100, "b": 150, "c": 120}) - 50/120) < 1e-9
assert divergence({"a": 100, "b": None}) != divergence({"a": 100, "b": None})  # nan
print("引擎测试全部通过")

import financial
assert abs(financial.justified_pb(0.12, 0.10, 0.03) - 0.09 / 0.07) < 1e-9
v = financial.value({"equity": 100e9, "net_income": 12e9, "shares": 1e9, "beta": 1.0}, rf=0.04, erp=0.06, g=0.03)
assert abs(v - 0.09 / 0.07 * 100) < 1e-6
print("金融股模型测试通过")

import value_view
d_ = {"fcf_hist": [100.0, 90.0, 80.0, 70.0], "capex_hist": [50.0, 40.0, 30.0, 20.0], "da_hist": [30.0, 40.0, 10.0, 25.0],
      "opinc_hist": [20.0, 18.0, 17.0, 15.0], "rev_hist": [100.0, 95.0, 90.0, 85.0], "equity": 100.0, "net_income": 20.0}
oe_ = value_view.owner_earnings(d_)
assert oe_ == [120.0, 90.0, 100.0, 70.0], oe_          # 加回 capex - min(capex, D&A)
assert value_view.owner_earnings({"fcf_hist": [1]}) is None
ck = {c[0]: c[1] for c in value_view.stability_checks(d_)}
assert ck["营收逐年增长"] and ck["ROE ≥ 15%"] and ck["经营利润率波动 ≤ 5 个百分点"]
p_ = DCFInput(fcf0=1, g1=0.05, g_term=0.02, wacc=0.09, net_debt=0, shares=10)
assert value_view.conservative_value(p_, 100, 0.04, 0.03, 0.05, 0.02) is not None
assert value_view.conservative_value(p_, -5, 0.04, 0.03, 0.05, 0.02) is None
print("价值投资视角测试通过")

import status
assert status.vote(80, 100, 0.15) == "低" and status.vote(100, 100, 0.15) == "中" and status.vote(120, 100, 0.15) == "高"
assert status.overall([]) == "不适用"
assert status.overall(["低", "低", "中"]) == "偏低估"      # 3 种中 2 低
assert status.overall(["低", "中", "中"]) == "适中"        # 仅 1/3 偏低，不够
assert status.overall(["低", "中"]) == "偏低估"            # 2 种中 1 低、无反对
assert status.overall(["低", "高", "中"]) == "分歧"
assert status.overall(["高", "高", "中"]) == "偏高估"
print("估值状态测试通过")

import model, peers
dd = {"rev_hist": [100.0], "fiscal_date": "2025-12-31",
      "consensus": [{"date": "2026-12-31", "rev": 110.0, "n": 10}, {"date": "2027-12-31", "rev": 121.0, "n": 9}, {"date": "2028-12-31", "rev": 133.1, "n": 9}]}
g, yrs, n = model.consensus_growth(dd); assert abs(g - 0.10) < 1e-9 and yrs == 3 and n == 9
assert model.consensus_growth({**dd, "consensus": [{**x, "n": 2} for x in dd["consensus"]]}) is None    # 分析师太少
assert model.consensus_growth({**dd, "consensus": [{"date": "2026-12-31", "rev": 900.0, "n": 10}]}) is None   # 数据异常
assert model.consensus_growth({"rev_hist": [100.0], "fiscal_date": "2025-12-31"}) is None
me = {"ticker": "X", "sector": "Tech", "currency": "USD", "price": 100.0, "shares": 1.0, "eps": 5.0, "ebitda": 10.0,
      "fcf_reported": [8.0], "debt": 0.0, "cash": 0.0}
snap = [{"代码": f"P{i}", "名称": "p", "sector": "Tech", "pe": pe, "ev_ebitda": ev, "p_fcf": pf}
        for i, (pe, ev, pf) in enumerate([(10, 8, 9), (12, 9, 10), (14, 10, 11), (16, 11, 12), (18, 12, 13)])]
snap.append({"代码": "O", "名称": "o", "sector": "Other", "pe": 99, "ev_ebitda": 99, "p_fcf": 99})
rows, pr = peers.peer_table(me, snap)
assert len(pr) == 5 and rows[0]["同行数"] == 5                          # 只取同板块，且排除自己
assert abs(rows[0]["中(中位)"] - 14 * 5) < 1e-9                          # P/E 中位 14 × EPS 5
assert abs(rows[0]["当前倍数"] - 20) < 1e-9 and rows[0]["当前所处分位%"] == 100.0
assert peers.peer_table(me, snap[:3])[0] == []                           # 同行不足4家不给结论
print("同行/一致预期测试通过")
