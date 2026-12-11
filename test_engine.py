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
