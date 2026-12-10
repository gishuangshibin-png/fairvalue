# 让手机也能用：三种方式

## 方式 A：同一 Wi-Fi 下直接访问（2 分钟，零成本，立刻能用）
1. 电脑运行：  py -m streamlit run app.py
2. 终端会显示 `Network URL: http://192.168.x.x:8501`
3. 手机连同一个 Wi-Fi，浏览器打开这个地址
4. Windows 弹出防火墙提示时，选「允许专用网络」
注意：电脑要开着、不休眠。

## 方式 B：临时公网链接，发给朋友试用（免费，无需注册）
1. 安装：  winget install Cloudflare.cloudflared   （装完重开 PowerShell）
2. 先让网站在本机运行，再开第二个 PowerShell 窗口：
   cloudflared tunnel --url http://localhost:8501
3. 输出里会有一个 https://xxxx.trycloudflare.com 链接，手机/朋友都能打开
注意：链接每次重启都会变，电脑关机就失效，只适合内测。

## 方式 C：正式部署到云端（24 小时在线，固定域名）
需要：GitHub 账号 + 一个支持 Docker 与持久卷的平台（Railway / Render / Fly.io）。
1. 把 fairvalue 文件夹推到 GitHub 私有仓库（.gitignore 已排除 data/ 和 .env）
2. 在平台选择「从 GitHub 部署」，识别到 Dockerfile 后构建
3. 添加环境变量 FMP_API_KEY
4. 添加持久卷(Volume/Disk)，挂载路径 /app/data   ← 必做，否则重启丢失用户与数据
5. 部署完成后拿到公网域名，手机直接访问；首次访问数据为空，容器启动后会自动刷新
   （免费 API 每次约 40 只，约 1–2 天补齐全部股票）
Render 可直接用仓库里的 render.yaml；平台价格与免费额度经常变化，以官网为准。

## 手机使用提示
- 页面切换、选股、登录都在左侧栏：点左上角「>」展开
- 可在手机浏览器选「添加到主屏幕」，像 App 一样一键打开
