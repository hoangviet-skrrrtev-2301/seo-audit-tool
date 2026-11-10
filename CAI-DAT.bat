@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === CAI DAT CONG CU THEO DOI SEO ===
where python >nul 2>nul
if errorlevel 1 (
  echo Chua co Python. Tai tai https://www.python.org/downloads/ va tick "Add python.exe to PATH" khi cai.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Tao moi truong Python rieng...
  python -m venv .venv
)
echo Cai thu vien (lan dau mat 1-3 phut)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
  echo Cai dat LOI - chup man hinh gui Claude.
  pause
  exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo Khong co Node.js - bo qua Lighthouse. Do toc do se can PAGESPEED_API_KEY trong file .env
) else (
  echo Cai Lighthouse de do toc do - lan dau mat 1-2 phut...
  call npm install --no-audit --no-fund --silent
)
echo.
echo Xong! Bam dup MO-CONG-CU-SEO.bat de mo cong cu.
pause
