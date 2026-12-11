@echo off
chcp 65001 >nul
cd /d %~dp0
py update_all.py
if "%1"=="" pause
