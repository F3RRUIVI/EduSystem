Set-Location $PSScriptRoot
$env:DATABASE_URL = 'sqlite:///demo.db'
if (Test-Path '.venv/Scripts/python.exe') { & '.venv/Scripts/python.exe' -m uvicorn main:app --host 127.0.0.1 --port 8000 }
else { python -m uvicorn main:app --host 127.0.0.1 --port 8000 }
