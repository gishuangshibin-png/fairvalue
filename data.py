"""数据层：Financial Modeling Prep (stable API) + 本地 JSON 缓存。
每只股票约 5 次请求（现金流/利润表/资产负债表/概况/历史比率）。字段名以 FMP 官方文档为准。"""
import json, os, time, requests

BASE = "https://financialmodelingprep.com/stable"
import store
CACHE = store.DATA_DIR
SCHEMA = 2


class QuotaError(Exception):
    pass


class PlanError(Exception):
    """402：该接口或该股票不在当前套餐范围内。"""


def _get(path, key, **params):
    r = requests.get(f"{BASE}/{path}", params={**params, "apikey": key}, timeout=20)
    if r.status_code == 402:
        raise PlanError(f"{path} {params.get('symbol', '')} 超出当前套餐范围（402）")
    if r.status_code == 429:
        raise QuotaError("今日 API 额度已用完（429）")
    try:
        r.raise_for_status()
    except requests.HTTPError:
        raise RuntimeError(f"{path} {params.get('symbol', '')} HTTP {r.status_code}") from None
    return r.json()


def _pos(rows, k):
    return [r[k] for r in rows if isinstance(r.get(k), (int, float)) and r[k] > 0]


def fetch(ticker: str, key: str, max_age_hours=24, cache_only=False):
    d, ts = store.load_stock(ticker)
    if d and d.get("schema") == SCHEMA and (cache_only or time.time() - ts < max_age_hours * 3600):
        d["_updated"] = ts
        return d
    if cache_only or not key:
        return None
    cf = _get("cash-flow-statement", key, symbol=ticker, limit=4)
    inc = _get("income-statement", key, symbol=ticker, limit=4)
    bs = _get("balance-sheet-statement", key, symbol=ticker, limit=1)
    pr = _get("profile", key, symbol=ticker)[0]
    try:
        ratios = _get("ratios", key, symbol=ticker, limit=5)
    except QuotaError:
        raise
    except Exception:
        ratios = []
    shares = inc[0]["weightedAverageShsOutDil"]
    eps = inc[0].get("epsDiluted")
    if eps is None and inc[0].get("netIncome") is not None:
        eps = inc[0]["netIncome"] / shares
    d = {
        "schema": SCHEMA, "ticker": ticker, "name": pr.get("companyName"),
        "sector": pr.get("sector"), "industry": pr.get("industry"),
        "price": pr["price"], "beta": pr.get("beta") or 1.0, "mcap": pr.get("marketCap"),
        "currency": cf[0].get("reportedCurrency", "USD"), "fiscal_date": cf[0].get("date"),
        # 扣除 SBC 的自由现金流（DCF 用），最新在前
        "fcf_hist": [c["operatingCashFlow"] - abs(c["capitalExpenditure"]) - (c.get("stockBasedCompensation") or 0) for c in cf],
        # 未扣 SBC 的口径（与历史 P/FCF 倍数口径一致）
        "fcf_reported": [c["operatingCashFlow"] - abs(c["capitalExpenditure"]) for c in cf],
        "rev_hist": [i["revenue"] for i in inc],
        "eps": eps, "ebitda": inc[0].get("ebitda"),
        "shares": shares,
        "debt": bs[0].get("totalDebt") or 0,
        "cash": bs[0].get("cashAndShortTermInvestments") or 0,
        "equity": bs[0].get("totalStockholdersEquity"), "net_income": inc[0].get("netIncome"),
        "capex_hist": [abs(c.get("capitalExpenditure") or 0) for c in cf],
        "da_hist": [c.get("depreciationAndAmortization") or 0 for c in cf],
        "opinc_hist": [i.get("operatingIncome") or 0 for i in inc],
        "hist_pe": _pos(ratios, "priceToEarningsRatio"),
        "hist_ev_ebitda": _pos(ratios, "enterpriseValueMultiple"),
        "hist_p_fcf": _pos(ratios, "priceToFreeCashFlowRatio"),
    }
    store.save_stock(ticker, d)
    d["_updated"] = time.time()
    return d


def get_rf(key: str):
    """美债10Y收益率（小数）。失败返回 None。每日缓存。"""
    fp = os.path.join(CACHE, "_rf.json")
    if os.path.exists(fp) and (not key or time.time() - os.path.getmtime(fp) < 24 * 3600):
        return json.load(open(fp)).get("rf")
    if not key:
        return None
    try:
        rf = _get("treasury-rates", key)[0]["year10"] / 100
        json.dump({"rf": rf}, open(fp, "w"))
        return rf
    except Exception:
        return None
