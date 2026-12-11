"""SQLite 存储：股票数据缓存、用户、自选、保存的情景。数据目录由 DATA_DIR 指定（部署时挂载持久卷）。"""
import os, json, time, re, sqlite3, hashlib, hmac, secrets

DATA_DIR = os.getenv("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
os.makedirs(DATA_DIR, exist_ok=True)
DB = os.path.join(DATA_DIR, "app.db")
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stocks(ticker TEXT PRIMARY KEY, js TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt TEXT, pw TEXT, created REAL);
CREATE TABLE IF NOT EXISTS watch(username TEXT, ticker TEXT, PRIMARY KEY(username, ticker));
CREATE TABLE IF NOT EXISTS scen(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, ticker TEXT, name TEXT, params TEXT, ts REAL);
"""


def _run(sql, args=()):
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    try:
        c.executescript(SCHEMA_SQL)
        rows = c.execute(sql, args).fetchall()
        c.commit()
        return rows
    finally:
        c.close()


# ---- 股票数据 ----
def save_stock(ticker, d):
    _run("INSERT OR REPLACE INTO stocks VALUES(?,?,?)", (ticker, json.dumps(d), time.time()))


def load_stock(ticker):
    r = _run("SELECT js, ts FROM stocks WHERE ticker=?", (ticker,))
    return (json.loads(r[0]["js"]), r[0]["ts"]) if r else (None, 0)


def stale(tickers, max_age_h=72):
    """需要刷新的股票：缺失的优先，其次最旧的。"""
    ts = {r["ticker"]: r["ts"] for r in _run("SELECT ticker, ts FROM stocks")}
    now = time.time()
    return sorted([t for t in tickers if now - ts.get(t, 0) > max_age_h * 3600], key=lambda t: ts.get(t, 0))


# ---- 用户 ----
def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def register(u, pw):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", u or ""):
        return False, "用户名需为 3-20 位字母、数字或下划线"
    if len(pw or "") < 8:
        return False, "密码至少 8 位"
    if _run("SELECT 1 FROM users WHERE username=?", (u,)):
        return False, "用户名已存在"
    salt = secrets.token_hex(16)
    _run("INSERT INTO users VALUES(?,?,?,?)", (u, salt, _hash(pw, salt), time.time()))
    return True, ""


def login(u, pw):
    r = _run("SELECT salt, pw FROM users WHERE username=?", (u or "",))
    if r and hmac.compare_digest(r[0]["pw"], _hash(pw or "", r[0]["salt"])):
        return True, ""
    return False, "用户名或密码错误"


# ---- 自选 ----
def watch(u, t): _run("INSERT OR IGNORE INTO watch VALUES(?,?)", (u, t))
def unwatch(u, t): _run("DELETE FROM watch WHERE username=? AND ticker=?", (u, t))
def watchlist(u): return [r["ticker"] for r in _run("SELECT ticker FROM watch WHERE username=? ORDER BY ticker", (u,))]


# ---- 情景 ----
def save_scenario(u, t, name, params):
    _run("INSERT INTO scen(username,ticker,name,params,ts) VALUES(?,?,?,?,?)", (u, t, name[:40], json.dumps(params), time.time()))


def scenarios(u, t):
    return [{"id": r["id"], "name": r["name"], "params": json.loads(r["params"]), "ts": r["ts"]}
            for r in _run("SELECT * FROM scen WHERE username=? AND ticker=? ORDER BY ts DESC", (u, t))]


def delete_scenario(u, sid): _run("DELETE FROM scen WHERE username=? AND id=?", (u, sid))


# ---- 云端种子数据：免费云平台重启会清空磁盘，启动时从 seed_stocks.json 恢复股票数据 ----
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed_stocks.json")


def export_seed(path=SEED):
    rows = _run("SELECT ticker, js, ts FROM stocks")
    json.dump([{"ticker": r["ticker"], "js": r["js"], "ts": r["ts"]} for r in rows], open(path, "w"))
    return len(rows)


def seed_if_empty():
    """同步种子数据：库里没有、或种子里的数据更新，就写入（名称保留旧的，实际是增量同步）。返回更新条数。"""
    if not os.path.exists(SEED):
        return 0
    have = {r["ticker"]: r["ts"] for r in _run("SELECT ticker, ts FROM stocks")}
    n = 0
    for r in json.load(open(SEED)):
        if r["ts"] > have.get(r["ticker"], 0):
            _run("INSERT OR REPLACE INTO stocks VALUES(?,?,?)", (r["ticker"], r["js"], r["ts"]))
            n += 1
    return n


def available(tickers):
    """库中已有数据的股票（保持 tickers 的顺序）。"""
    have = {r["ticker"] for r in _run("SELECT ticker FROM stocks")}
    return [t for t in tickers if t in have]
