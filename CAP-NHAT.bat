@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   CAP NHAT CONG CU QUAN TRI SEO (GIU NGUYEN 100%% DU LIEU)
echo ============================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0cap-nhat.ps1"
echo.
pause
