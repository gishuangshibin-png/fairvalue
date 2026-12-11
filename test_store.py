import os, tempfile
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import store
assert store.register("alice_1", "password123")[0]
assert not store.register("alice_1", "password123")[0]          # 重名
assert not store.register("a", "password123")[0]                # 用户名非法
assert not store.register("bob", "short")[0]                    # 密码太短
assert store.login("alice_1", "password123")[0]
assert not store.login("alice_1", "wrongpass1")[0]
store.watch("alice_1", "AAPL"); store.watch("alice_1", "AAPL")
assert store.watchlist("alice_1") == ["AAPL"]
store.unwatch("alice_1", "AAPL"); assert store.watchlist("alice_1") == []
store.save_scenario("alice_1", "AAPL", "乐观", {"g1": 12.0, "g_term": 2.5, "wacc": 9.0})
s = store.scenarios("alice_1", "AAPL"); assert s[0]["params"]["g1"] == 12.0
assert store.scenarios("bob", "AAPL") == []                      # 用户隔离
store.delete_scenario("alice_1", s[0]["id"]); assert store.scenarios("alice_1", "AAPL") == []
store.save_stock("AAPL", {"schema": 2}); d, ts = store.load_stock("AAPL"); assert d["schema"] == 2
assert store.stale(["AAPL", "MSFT"]) == ["MSFT"]
print("存储层测试通过")
# 种子数据导出/导入
import json, tempfile, importlib
store.save_stock("MSFT", {"schema": 2, "x": 1})
store.SEED = os.path.join(os.environ["DATA_DIR"], "seed.json")
assert store.export_seed(store.SEED) == 2
os.environ["DATA_DIR"] = tempfile.mkdtemp()
seed_path = store.SEED
importlib.reload(store); store.SEED = seed_path
assert store.seed_if_empty() == 2 and store.load_stock("MSFT")[0]["x"] == 1
assert store.seed_if_empty() == 0                                # 已有数据不重复导入
print("种子数据测试通过")

# 种子更新：库里已有旧数据时，较新的种子应覆盖
import time as _t
rows = json.load(open(store.SEED)); rows[0]["js"] = json.dumps({"schema": 2, "x": 99}); rows[0]["ts"] = _t.time() + 100
json.dump(rows, open(store.SEED, "w"))
assert store.seed_if_empty() == 1
print("种子增量更新测试通过")

assert store.available(["MSFT", "ZZZ", "AAPL"]) == ["MSFT"] or "MSFT" in store.available(["MSFT", "ZZZ"])
print("available 测试通过")
