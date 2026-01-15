@echo off
set MINGW=C:\Users\SystemX\Documents\mingw64
set PATH=%MINGW%\bin;%PATH%
chcp 65001 >nul
title Agent Compiler

echo ══════════════════════════════════════════════════
echo   Agent C++ Compiler
echo ══════════════════════════════════════════════════
echo.

:: Ask for build mode
echo Выберите режим сборки:
echo   1. Release (консоль скрыта)
echo   2. Dev (консоль видна)
echo.
set /p BUILD_MODE="Введите номер [1/2]: "

set EXTRA_FLAGS=
if "%BUILD_MODE%"=="1" (
    set EXTRA_FLAGS=-DRELEASE_BUILD -mwindows
    echo [*] Режим: Release (консоль скрыта)
) else (
    set EXTRA_FLAGS=
    echo [*] Режим: Dev (консоль видна)
)
echo.

:: Check for g++ (MinGW)
where g++ >nul 2>&1
if %errorlevel%==0 (
    echo [+] Found MinGW g++
    echo [*] Compiling with g++...

    :: Kill existing agent if running
    taskkill /F /IM agent.exe >nul 2>&1

    :: Compile
    g++ -static -std=c++17 %EXTRA_FLAGS% -o agent.exe agent.cpp -lws2_32 -lwinhttp -lole32 -loleaut32 -lgdi32 -lgdiplus -lshlwapi -ladvapi32 -lcrypt32 -lbcrypt -lshell32 -luuid -lwinmm -lpsapi
    
    if %errorlevel%==0 (
        echo.
        echo [+] SUCCESS! Created: agent.exe
        echo [+] Size: 
        for %%A in (agent.exe) do echo     %%~zA bytes
    ) else (
        echo.
        echo [-] Compilation FAILED
    )
    goto :end
)

:: Check for cl.exe (MSVC)
where cl >nul 2>&1
if %errorlevel%==0 (
    echo [+] Found MSVC cl.exe
    echo [*] Compiling with MSVC...
    echo.
    
    set MSVC_EXTRA=
    if "%BUILD_MODE%"=="1" set MSVC_EXTRA=/DRELEASE_BUILD
    
    cl /std:c++17 /O2 /EHsc %MSVC_EXTRA% /Fe:agent.exe agent.cpp ^
        ws2_32.lib winhttp.lib ole32.lib oleaut32.lib ^
        gdi32.lib gdiplus.lib shlwapi.lib advapi32.lib ^
        crypt32.lib bcrypt.lib shell32.lib uuid.lib psapi.lib ^
        /link /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup
    
    if %errorlevel%==0 (
        echo.
        echo [+] SUCCESS! Created: agent.exe
        del *.obj >nul 2>&1
    ) else (
        echo.
        echo [-] Compilation FAILED
    )
    goto :end
)

:: No compiler found
echo [-] ERROR: No C++ compiler found!
echo.
echo Install one of these:
echo   1. MinGW-w64: https://winlibs.com/
echo   2. Visual Studio Build Tools: https://visualstudio.microsoft.com/downloads/
echo.
echo After installing MinGW, add to PATH:
echo   C:\mingw64\bin
echo.

:end
echo.
echo ══════════════════════════════════════════════════
pause
