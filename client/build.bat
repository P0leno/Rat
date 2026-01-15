@echo off
set MINGW=C:\Users\SystemX\Downloads\winlibs-x86_64-posix-seh-gcc-15.2.0-mingw-w64ucrt-13.0.0-r5\mingw64
set PATH=%MINGW%\bin;%PATH%
chcp 65001 >nul
title RAT Agent Compiler

echo ══════════════════════════════════════════════════
echo   RAT Agent C++ Compiler
echo ══════════════════════════════════════════════════
echo.

:: Check for g++ (MinGW)
where g++ >nul 2>&1
if %errorlevel%==0 (
    echo [+] Found MinGW g++
    echo [*] Compiling with g++...
    echo.
    
    g++ -std=c++17 -O2 -mwindows ^
        -static-libgcc -static-libstdc++ ^
        -o agent.exe agent.cpp ^
        -lws2_32 -lwinhttp -lole32 -loleaut32 ^
        -lgdi32 -lgdiplus -lshlwapi -ladvapi32 ^
        -lcrypt32 -lbcrypt -lshell32 -luuid -lpsapi
    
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
    
    cl /std:c++17 /O2 /EHsc /Fe:agent.exe agent.cpp ^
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
