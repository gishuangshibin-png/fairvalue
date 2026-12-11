import os, tempfile, base64, update_all as u

assert u.git_blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"   # 与 git hash-object 一致
d = tempfile.mkdtemp(); env = os.path.join(d, ".env")
open(env, "w", encoding="utf-8").write('# c\nFOO_T=abc\nBAR_T = "x y"\nFMP_API_KEY=keep\n')
os.environ["FMP_API_KEY"] = "sys"; u.load_env(env)
assert os.environ["FOO_T"] == "abc" and os.environ["BAR_T"] == "x y" and os.environ["FMP_API_KEY"] == "sys"

f = os.path.join(d, "seed.json"); open(f, "wb").write(b'[{"a":1}]')
class R:
    def __init__(s, c, j=None): s.status_code, s._j, s.text = c, j or {}, ""
    def json(s): return s._j
class H:
    def __init__(s, get): s.g, s.puts = get, []
    def get(s, *a, **k): return s.g
    def put(s, url, headers=None, json=None, timeout=0): s.puts.append(json); return R(201)
same = H(R(200, {"sha": u.git_blob_sha(b'[{"a":1}]')}))
assert u.upload_seed("o/r", "t", file=f, http=same) == "skipped" and not same.puts          # 未变化不上传
diff = H(R(200, {"sha": "old"}))
assert u.upload_seed("o/r", "t", file=f, http=diff) == "uploaded"
assert diff.puts[0]["sha"] == "old" and base64.b64decode(diff.puts[0]["content"]) == b'[{"a":1}]'
new = H(R(404))
assert u.upload_seed("o/r", "t", file=f, http=new) == "uploaded" and "sha" not in new.puts[0]   # 新文件
try:
    u.upload_seed("o/r", "t", file=f, http=H(R(401))); assert False
except RuntimeError: pass
print("更新脚本测试通过")
