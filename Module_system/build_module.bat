@echo off
setlocal
pushd "%~dp0"
python build_module.py %*
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" (
    echo.
    echo BUILD FAILED with exit code %RC%.
    exit /b %RC%
)
exit /b 0