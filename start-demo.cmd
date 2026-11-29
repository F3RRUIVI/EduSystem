@echo off
cd /d "%~dp0"
set "DATABASE_URL=sqlite:///%CD%\demo.db"
python -m uvicorn main:app --reload
