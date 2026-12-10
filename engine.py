"""估值引擎：纯函数，不依赖网络，便于测试。金额单位自洽即可（都用美元）。"""
from dataclasses import dataclass, replace


@dataclass
class DCFInput:
    fcf0: float            # 基期自由现金流（已扣除股权激励 SBC）
    g1: float              # 前 high_growth_years 年的年增长率，如 0.12
    g_term: float          # 永续增长率，如 0.025
    wacc: float            # 折现率，如 0.09
    net_debt: float        # 净债务 = 总债务 - 现金及短期投资（可为负）
    shares: float          # 稀释后股本
    years: int = 10        # 显式预测期
    high_growth_years: int = 5  # 高增长期，之后线性衰减到 g_term


def project_fcf(p: DCFInput) -> list[float]:
    out, f = [], p.fcf0
    fade = p.years - p.high_growth_years
    for t in range(1, p.years + 1):
        if t <= p.high_growth_years:
            g = p.g1
        else:
            g = p.g1 + (p.g_term - p.g1) * (t - p.high_growth_years) / fade
        f *= 1 + g
        out.append(f)
    return out


def dcf_value(p: DCFInput) -> dict:
    if p.wacc <= p.g_term:
        raise ValueError("折现率必须大于永续增长率")
    fcfs = project_fcf(p)
    pv_fcf = sum(f / (1 + p.wacc) ** t for t, f in enumerate(fcfs, 1))
    tv = fcfs[-1] * (1 + p.g_term) / (p.wacc - p.g_term)
    pv_tv = tv / (1 + p.wacc) ** p.years
    ev = pv_fcf + pv_tv
    equity = ev - p.net_debt
    return {
        "fcfs": fcfs, "pv_fcf": pv_fcf, "pv_tv": pv_tv, "ev": ev,
        "equity": equity, "per_share": equity / p.shares,
        "tv_share": pv_tv / ev if ev else float("nan"),  # 终值占比，越高越不可靠
    }


def reverse_dcf(p: DCFInput, price: float, lo=-0.30, hi=0.80):
    """二分法：反推让 DCF 价值 = 当前股价所需的 g1（市场隐含增长率）。无解返回 None。"""
    f = lambda g: dcf_value(replace(p, g1=g))["per_share"] - price
    if p.fcf0 <= 0 or f(lo) * f(hi) > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def sensitivity(p: DCFInput, g_list, wacc_list):
    return [[dcf_value(replace(p, g1=g, wacc=w))["per_share"]
             if w > p.g_term else float("nan") for g in g_list] for w in wacc_list]


def scenarios(p: DCFInput, spread_g=0.04, spread_w=0.01) -> dict:
    """悲观 / 基准 / 乐观：增长率 ∓4 个百分点，折现率 ±1 个百分点。"""
    return {
        "悲观": dcf_value(replace(p, g1=p.g1 - spread_g, wacc=p.wacc + spread_w))["per_share"],
        "基准": dcf_value(p)["per_share"],
        "乐观": dcf_value(replace(p, g1=p.g1 + spread_g, wacc=max(p.wacc - spread_w, p.g_term + 0.005)))["per_share"],
    }


def capm_wacc(rf, beta, erp, mcap, debt, kd=0.05, tax=0.21) -> float:
    ke = rf + beta * erp
    v = mcap + debt
    return ke * mcap / v + kd * (1 - tax) * debt / v


# ===================== V2：相对估值 / 分歧度 =====================
def percentile_rank(hist, x) -> float:
    """x 在历史序列中的分位（0-100）：历史值中不高于 x 的占比。"""
    hist = [h for h in hist if h is not None]
    return 100.0 * sum(h <= x for h in hist) / len(hist) if hist else float("nan")


def multiple_value(kind, mult, eps=None, ebitda=None, fcf_ps=None, net_debt=0.0, shares=1.0):
    """用倍数反推每股价值；基数 ≤ 0 时返回 None（该方法不适用）。"""
    if kind == "pe":
        return mult * eps if eps and eps > 0 else None
    if kind == "ev_ebitda":
        return (mult * ebitda - net_debt) / shares if ebitda and ebitda > 0 else None
    if kind == "p_fcf":
        return mult * fcf_ps if fcf_ps and fcf_ps > 0 else None
    raise ValueError(kind)


def divergence(values: dict) -> float:
    """模型分歧度 = (最高-最低)/中位数。越大说明各方法越不一致。"""
    v = sorted(x for x in values.values() if x is not None and x > 0)
    if len(v) < 2:
        return float("nan")
    med = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    return (v[-1] - v[0]) / med
