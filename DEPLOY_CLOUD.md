# 部署到 Streamlit Community Cloud（免费，手机直接访问）

## 重要提醒
- 免费云端磁盘会在重启后清空：**股票数据靠 seed_stocks.json 自动恢复，但用户账号/自选/情景会丢**。仅适合内测。
- 把 FMP 的数据放进公开仓库属于对外分发，可能违反其条款。**请使用私有(Private)仓库**，并确认 Streamlit 账号可部署私有仓库。

## 步骤
1. 先在电脑上准备好数据：
   $env:FMP_API_KEY="你的key"; py refresh.py        （今天+明天各跑一次补齐）
   py export_seed.py                                  （生成 seed_stocks.json）
2. 注册 GitHub（github.com），右上角 + → New repository，名称随意，选 **Private**，创建。
3. 在仓库页面点 "uploading an existing file"，把 fairvalue 文件夹里的**所有文件**拖进去
   （包括 .streamlit 文件夹和 seed_stocks.json；不要上传 data 文件夹、.env）。点 Commit changes。
4. 打开 share.streamlit.io，用 GitHub 登录并授权访问该私有仓库。
5. 点 Create app → 选择该仓库，Branch 选 main，Main file path 填 app.py，点 Deploy。
6. 等 2–5 分钟，得到 https://xxx.streamlit.app 链接，手机直接打开。
7. 不要设置 FMP_API_KEY（网站只读数据，不消耗额度）。
8. 以后更新数据：本机 refresh.py → export_seed.py → 把新的 seed_stocks.json 重新上传覆盖，云端会自动重启。
