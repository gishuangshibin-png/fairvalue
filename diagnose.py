"""诊断 FMP 402：逐个测试接口和股票，看哪些被套餐限制。约消耗 10 次请求。
用法：$env:FMP_API_KEY="你的key"; py diagnose.py"""
import os, sys, requests

key = os.environ.get("FMP_API_KEY") or sys.exit("请先设置 FMP_API_KEY")
B = "https://financialmodelingprep.com/stable"


def t(path, **p):
    r = requests.get(f"{B}/{path}", params={**p, "apikey": key}, timeout=20)
    body = r.text[:110].replace(key, "***").replace("\n", " ")
    print(f"{r.status_code}  {path:26s} {p.get('symbol', ''):6s} {body}")


print("--- 接口测试（AAPL）---")
for path in ["profile", "income-statement", "balance-sheet-statement", "cash-flow-statement", "ratios"]:
    t(path, symbol="AAPL", limit=1)
t("treasury-rates")
print("--- 股票测试（profile）---")
for s in ["MSFT", "JPM", "BABA", "TSM", "BA"]:
    t("profile", symbol=s)
