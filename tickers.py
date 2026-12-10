# 第一批 50 只：均为非金融公司（银行/保险不适用 DCF，后续用 P/B-ROE 另做）
TICKERS = """AAPL MSFT GOOGL AMZN NVDA META TSLA AVGO ORCL ADBE CRM AMD INTC QCOM CSCO TXN NFLX
COST WMT HD MCD NKE SBUX KO PEP PG JNJ UNH LLY PFE MRK ABBV TMO ABT XOM CVX CAT DE HON GE
UPS BA DIS CMCSA VZ BABA PDD JD BIDU TSM
JPM BAC WFC C GS MS AXP SCHW""".split()

# 外国发行人：财报币种非美元、ADS 与普通股比例不同。以下为默认值，请自行核对更新。
FOREIGN = {
    "BABA": {"fx": 0.14, "ads_ratio": 8},    # 人民币, 1 ADS = 8 普通股
    "PDD":  {"fx": 0.14, "ads_ratio": 4},
    "JD":   {"fx": 0.14, "ads_ratio": 2},
    "BIDU": {"fx": 0.14, "ads_ratio": 8},
    "TSM":  {"fx": 0.031, "ads_ratio": 5},   # 新台币, 1 ADR = 5 普通股
}
