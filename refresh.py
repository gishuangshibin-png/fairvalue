"""后台刷新任务：按额度分批更新股票池。用户访问网站时不会触发 API 调用。
用法：FMP_API_KEY=xxx python refresh.py   （部署后由 start.sh 每 24 小时自动运行）"""
import os, time
import json
from data import fetch, get_rf, QuotaError, PlanError
from store import DATA_DIR
from store import stale
from tickers import TICKERS

key = os.environ.get("FMP_API_KEY", "")
if not key:
    raise SystemExit("未设置 FMP_API_KEY，跳过刷新")
limit = int(os.getenv("REFRESH_MAX", "38"))      # 每只约 6 次请求，免费版 250 次/天
print("美债10Y:", get_rf(key))
skip_fp = os.path.join(DATA_DIR, "skip.json")   # 因套餐限制(402)取不到的股票，下次自动跳过
skip = set(json.load(open(skip_fp))) if os.path.exists(skip_fp) else set()
for t in [x for x in stale(TICKERS, int(os.getenv("REFRESH_AGE_H", "72"))) if x not in skip][:limit]:
    try:
        fetch(t, key, max_age_hours=0)
        print("updated", t)
    except QuotaError as e:
        print(e); break
    except PlanError as e:
        print("跳过", t, e); skip.add(t); json.dump(sorted(skip), open(skip_fp, "w"))
    except Exception as e:
        print("failed", t, e)
    time.sleep(0.3)
