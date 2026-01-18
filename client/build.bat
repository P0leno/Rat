@echo off
REM Remka Build Script - Loader + Python Modules

echo ==========================================
echo  Remka Build System
echo ==========================================
echo.

set SRC=src
set BUILD=build
set AGENTS=..\bot\agents
set GCC=C:\Users\SystemX\Documents\mingw64\bin\g++.exe

REM Ask for build mode
echo Select build mode:
echo   1. Release (hidden window, encrypted scripts)
echo   2. Dev (console window, logs enabled)
echo.
set /p MODE="Enter choice (1 or 2): "

if "%MODE%"=="2" (
    set BUILD_FLAGS=-std=c++17 -O2 -static -DDEV_BUILD
    set BUILD_TYPE=DEV
    echo.
    echo [DEV MODE] Console window enabled
) else (
    set BUILD_FLAGS=-std=c++17 -O2 -static -DRELEASE_BUILD -mwindows
    set BUILD_TYPE=RELEASE
    echo.
    echo [RELEASE MODE] Hidden window, encrypted scripts
)

REM Create directories
if not exist %BUILD% mkdir %BUILD%
if not exist %AGENTS% mkdir %AGENTS%

echo.
echo ==========================================
echo  Building Loader (mig.exe) - %BUILD_TYPE%
echo ==========================================
%GCC% %BUILD_FLAGS% -o %BUILD%\mig.exe %SRC%\loader.cpp -lws2_32 -lwinhttp -ladvapi32 -lshlwapi -lshell32
if %ERRORLEVEL% NEQ 0 goto :error

echo.
echo ==========================================
echo  Encrypting and copying Python modules...
echo ==========================================

REM Encrypt Python files using simple XOR before copying
python -c "import os, sys; key=b'iausdfgawiIUIII'; [open(os.path.join('%AGENTS%',f),'wb').write(bytes([b^key[i%%len(key)] for i,b in enumerate(open(os.path.join('.',f),'rb').read())])) for f in ['agent.py']+[f for f in os.listdir('modules') if f.endswith('.py')]]" 2>nul

if %ERRORLEVEL% NEQ 0 (
    echo [!] Python encryption failed, copying plain files...
    copy /Y agent.py %AGENTS%\
    copy /Y modules\*.py %AGENTS%\
) else (
    echo [+] Python files encrypted and copied
)

echo.
echo ==========================================
echo  BUILD COMPLETE! [%BUILD_TYPE%]
echo ==========================================
echo.
echo Loader: %BUILD%\mig.exe
echo Modules: %AGENTS%\*.py
goto :end

:error
echo.
echo ==========================================
echo  BUILD FAILED!
echo ==========================================
exit /b 1

:end
