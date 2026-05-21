@echo off
REM AIEFS Server — Windows quick start
cd /d "%~dp0"

if exist "..\ai-engineering-from-scratch\phases\" (
    echo 📚 Found course at ..\ai-engineering-from-scratch
) else (
    echo ⚠️  Course not found at ..\ai-engineering-from-scratch
    echo    Clone it: git clone https://github.com/rohitg00/ai-engineering-from-scratch.git
)

python serve.py %*
pause
