Set-Location $PSScriptRoot
$env:DATABASE_URL = 'sqlite:///' + (Join-Path $PSScriptRoot 'demo.db').Replace('\','/')
python -m uvicorn main:app --reload
