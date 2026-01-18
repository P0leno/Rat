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
echo   2. Dev (console window, plain scripts)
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
if not exist %AGENTS%\modules mkdir %AGENTS%\modules

echo.
echo ==========================================
echo  Building Loader (mig.exe) - %BUILD_TYPE%
echo ==========================================
%GCC% %BUILD_FLAGS% -o %BUILD%\mig.exe %SRC%\loader.cpp -lws2_32 -lwinhttp -ladvapi32 -lshlwapi -lshell32
if %ERRORLEVEL% NEQ 0 goto :error

echo.
echo ==========================================
echo  Processing Python scripts...
echo ==========================================

if "%MODE%"=="2" (
    echo [DEV] Copying plain files...
    copy /Y agent.py %AGENTS%\
    copy /Y modules\*.py %AGENTS%\modules\
) else (
    echo [RELEASE] Encrypting and obfuscating...
    python obfuscate.py . %AGENTS%
    if %ERRORLEVEL% NEQ 0 (
        echo [!] Obfuscation failed, copying plain...
        copy /Y agent.py %AGENTS%\
        copy /Y modules\*.py %AGENTS%\modules\
    )
)

echo.
echo ==========================================
echo  BUILD COMPLETE! [%BUILD_TYPE%]
echo ==========================================
echo.
echo Loader: %BUILD%\mig.exe
echo Agent: %AGENTS%\agent.py
echo Modules: %AGENTS%\modules\
goto :end

:error
echo.
echo ==========================================
echo  BUILD FAILED!
echo ==========================================
exit /b 1

:end
