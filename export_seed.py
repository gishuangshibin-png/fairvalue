"""把本机数据库里的股票数据导出为 seed_stocks.json，上传到 GitHub 后云端启动时自动导入。"""
import store
print("已导出", store.export_seed(), "只股票 -> seed_stocks.json")
