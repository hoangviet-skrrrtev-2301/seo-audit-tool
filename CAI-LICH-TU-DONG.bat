@echo off
cd /d "%~dp0"
echo === CAI LICH TU DONG - CONG CU THEO DOI SEO ===
echo Moi sang 8:30: quet site. Moi tuan: Search Console + index + toc do. Ngay 3 hang thang: bao cao thang.
echo May tat luc 8:30 thi Windows chay bu khi bat may.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0lich-tu-dong.ps1" cai 08:30
pause
