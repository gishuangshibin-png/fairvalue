# 美股公允价值工作台 V3

## 架构
- 用户访问网站：只读 SQLite，**不调用外部 API，不需要 Key**
- 后台任务 refresh.py：每 24h 按额度分批更新股票池（每只约 5 次请求）
- 数据与用户都在 DATA_DIR（默认 ./data），部署时务必挂载持久卷

## 本地运行（Windows PowerShell）
```powershell
py -m pip install -r requirements.txt
$env:FMP_API_KEY="你的key"
py refresh.py                 # 先拉一批数据（每次最多 40 只，次日再跑补齐）
py -m streamlit run app.py    # 不设 Key 也能浏览，仅无法拉新数据
```
测试：`py test_engine.py` / `py test_store.py` / `py test_app.py`

## 部署（Docker，Railway / Render / Fly.io / 任意 VPS 均可）
1. 把项目推到 GitHub（.gitignore 已排除 data/ 与 .env）
2. 在平台新建服务，选 Dockerfile 部署
3. 设置环境变量：`FMP_API_KEY`
4. **挂载持久卷到 /app/data**（否则重启后用户与数据丢失）
5. 容器启动后自动运行刷新任务 + 网站；绑定域名即可

## 升级自 V2
旧的 cache/ 文件夹不再使用，可删除；首次运行 refresh.py 重新拉取数据。

## 上线前清单
1. 法律声明页为模板，必须请律师审核（含用户数据、跨境服务、投资咨询边界）
2. 登录为基础用户名密码方案，无找回密码与限流；正式运营建议接入成熟身份服务
3. 核对 FMP 字段与 5 只外国发行人的汇率/ADS 比例；AAPL 与 Excel 手算对齐
4. 免费 API 的数据授权用于公开展示可能受限，商用请查 FMP 条款或购买商业授权

## 尚未包含
支付订阅、金融股(P/B-ROE)估值、财报中文摘要、邮件提醒、管理后台。
