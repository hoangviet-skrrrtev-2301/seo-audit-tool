@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Chua cai dat - dang chay CAI-DAT.bat...
  call CAI-DAT.bat
)
set PYTHONUTF8=1
echo Dang mo cong cu SEO tai http://localhost:8501 ...
echo (Giu cua so nay mo trong luc dung. Dong cua so = tat cong cu.)
start "" http://localhost:8501
".venv\Scripts\python.exe" -m streamlit run app.py
