#!/bin/sh
# 后台每 24 小时刷新一次数据（无 FMP_API_KEY 时自动跳过），前台跑网站
( while true; do python refresh.py; sleep 86400; done ) &
exec streamlit run app.py --server.port=${PORT:-8501} --server.address=0.0.0.0 --server.headless=true
