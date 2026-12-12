# 数据更新：两种自动化方式

## 方式 A：本机一键脚本（双击 update.bat）
1. 在项目文件夹新建文本文件，命名为 `.env`（注意前面有点，没有 .txt 后缀），内容：
       FMP_API_KEY=你的FMP key
       GITHUB_TOKEN=你的GitHub令牌
       GITHUB_REPO=gishuangshibin-png/fairvalue
2. 生成 GitHub 令牌：GitHub 头像 → Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token；Repository access 选 Only select repositories → 选你的仓库；
   Permissions → Repository permissions → Contents 选 Read and write；有效期选 90 天；生成后复制（只显示一次）。
3. 双击 `update.bat`：自动刷新 → 导出 → 上传。结果记录在 update.log。
4. 想每天自动跑：Windows「任务计划程序」→ 创建基本任务 → 每天 → 操作选「启动程序」，
   程序填 update.bat 的完整路径，参数填 auto。（电脑需开机）
注意：.env 里有密钥，绝不要上传到 GitHub。令牌过期后需重新生成并更新 .env。

## 方式 B：GitHub 自动任务（推荐，电脑不用开机）
1. 把 `.github/workflows/update.yml` 上传到仓库（保持这个路径；网页上传时可拖整个 .github 文件夹）。
2. 仓库 Settings → Secrets and variables → Actions → New repository secret，
   Name 填 FMP_API_KEY，Secret 填你的 key。
3. 仓库 Actions 页面 → 左侧 update-data → Run workflow，手动跑一次验证；之后每天自动运行。
4. 云端运行结束会自动提交 seed_stocks.json，Streamlit 随之重新部署。
局限：因套餐限制被跳过的股票(skip.json)不会跨次保留，每次可能重试几只；仓库须保持 Private。

## 额度
股票池 58 只，每只约 6 次请求，免费版每天约 250 次；每次最多刷新 40 只，补齐需 2 天，之后每天只刷新过期的。
