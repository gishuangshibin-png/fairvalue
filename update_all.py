"""一键更新：刷新数据 → 导出 seed_stocks.json → 自动上传到 GitHub（触发云端网站重新部署）。
配置写在同目录的 .env 文件里（该文件已被 .gitignore 排除，切勿上传）：
  FMP_API_KEY=你的FMP key
  GITHUB_TOKEN=你的GitHub令牌（权限：仓库 Contents 读写）
  GITHUB_REPO=用户名/仓库名
  GITHUB_BRANCH=main          （可选）
  REFRESH_MAX=40              （可选，每次最多刷新只数）
  REFRESH_AGE_H=72            （可选，超过多少小时算过期；填 0 强制全部刷新）
"""
import base64, hashlib, os, subprocess, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = os.path.join(HERE, "seed_stocks.json")
LOG = os.path.join(HERE, "update.log")


def log(msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_env(path=os.path.join(HERE, ".env")):
    """读取 KEY=VALUE；已存在的系统环境变量优先。"""
    if not os.path.exists(path):
        return
    for ln in open(path, encoding="utf-8-sig"):
        ln = ln.strip()
        if ln and not ln.startswith("#") and "=" in ln:
            k, v = ln.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def upload_seed(repo, token, branch="main", path="seed_stocks.json", file=SEED, http=requests):
    """用 GitHub API 上传/覆盖文件；内容没变则跳过。返回 'skipped' / 'uploaded'。"""
    data = open(file, "rb").read()
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    r = http.get(url, headers=h, params={"ref": branch}, timeout=30)
    sha = None
    if r.status_code == 200:
        sha = r.json().get("sha")
        if sha == git_blob_sha(data):
            return "skipped"
    elif r.status_code != 404:
        raise RuntimeError(f"读取仓库失败 HTTP {r.status_code}：请检查 GITHUB_REPO / GITHUB_TOKEN 权限")
    body = {"message": f"data: update {time.strftime('%Y-%m-%d')}", "content": base64.b64encode(data).decode(), "branch": branch}
    if sha:
        body["sha"] = sha
    r = http.put(url, headers=h, json=body, timeout=60)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"上传失败 HTTP {r.status_code}：{r.text[:200]}")
    return "uploaded"


def run(script):
    return subprocess.run([sys.executable, os.path.join(HERE, script)], cwd=HERE).returncode


def main():
    load_env()
    if not os.environ.get("FMP_API_KEY"):
        log("缺少 FMP_API_KEY，请在 .env 里填写"); return 1
    log("步骤 1/3：刷新数据")
    if run("refresh.py") != 0:
        log("刷新出错（可能是额度用完），继续用已有数据导出")
    log("步骤 2/3：导出 seed_stocks.json")
    if run("export_seed.py") != 0:
        log("导出失败"); return 1
    repo, token = os.environ.get("GITHUB_REPO"), os.environ.get("GITHUB_TOKEN")
    if not (repo and token):
        log("步骤 3/3：未配置 GITHUB_TOKEN / GITHUB_REPO，请手动上传 seed_stocks.json 到 GitHub"); return 0
    log("步骤 3/3：上传到 GitHub")
    try:
        res = upload_seed(repo, token, os.environ.get("GITHUB_BRANCH", "main"))
    except Exception as e:
        log(f"上传失败：{e}"); return 1
    log("数据没有变化，无需上传" if res == "skipped" else "已上传，云端网站将在 1–3 分钟内自动更新")
    return 0


if __name__ == "__main__":
    sys.exit(main())
