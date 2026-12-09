# MediGrid AI Local Launcher
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting MediGrid AI FastAPI Backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting MediGrid AI Vite Frontend on http://localhost:5173 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:PATH = 'C:\Users\user\AppData\Local\Programs\nodejs;' + `$env:PATH; cd '$root\frontend'; & 'C:\Users\user\AppData\Local\Programs\nodejs\npm.cmd' run dev"
