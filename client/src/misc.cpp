// Windows Service Host Helper
// (c) Microsoft Corporation

#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0601

#include <windows.h>
#include <shellapi.h>
#include <mmsystem.h>
#include <string>
#include <vector>
#include <iostream>
#include <fstream>
#include <sstream>
#include <filesystem>
#include <random>
#include <thread>

#include "crypto.hpp"
#include "obf.hpp"

#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "winmm.lib")

namespace fs = std::filesystem;

std::string generate_uuid() {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<> dis(0, 15);
    std::stringstream ss;
    for (int i = 0; i < 6; i++) ss << std::hex << dis(gen);
    return ss.str();
}

std::vector<unsigned char> base64_decode(const std::string& encoded) {
    static const int T[256] = {
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,62,-1,-1,-1,63,
        52,53,54,55,56,57,58,59,60,61,-1,-1,-1,-1,-1,-1,
        -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,10,11,12,13,14,
        15,16,17,18,19,20,21,22,23,24,25,-1,-1,-1,-1,-1,
        -1,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,
        41,42,43,44,45,46,47,48,49,50,51,-1,-1,-1,-1,-1
    };
    std::vector<unsigned char> result;
    int val = 0, valb = -8;
    for (unsigned char c : encoded) {
        if (T[c] == -1) break;
        val = (val << 6) + T[c];
        valb += 6;
        if (valb >= 0) {
            result.push_back((val >> valb) & 0xFF);
            valb -= 8;
        }
    }
    return result;
}

std::string exec_command(const std::string& cmd) {
    std::string result;
    SECURITY_ATTRIBUTES sa = {sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
    HANDLE hRead, hWrite;
    if (!CreatePipe(&hRead, &hWrite, &sa, 0)) return "";
    SetHandleInformation(hRead, HANDLE_FLAG_INHERIT, 0);
    STARTUPINFOA si = {sizeof(STARTUPINFOA)};
    si.dwFlags = STARTF_USESHOWWINDOW | STARTF_USESTDHANDLES;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = hWrite;
    si.hStdError = hWrite;
    PROCESS_INFORMATION pi;
    std::string cmdLineStr = "cmd.exe /c " + cmd;
    std::vector<char> cmdLine(cmdLineStr.begin(), cmdLineStr.end());
    cmdLine.push_back(0);
    if (CreateProcessA(nullptr, cmdLine.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
        CloseHandle(hWrite);
        char buffer[4096] = {0};
        DWORD bytesRead;
        while (ReadFile(hRead, buffer, sizeof(buffer) - 1, &bytesRead, nullptr) && bytesRead > 0) {
            buffer[bytesRead] = 0;
            result += buffer;
        }
        WaitForSingleObject(pi.hProcess, 10000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    } else {
        CloseHandle(hWrite);
    }
    CloseHandle(hRead);
    return result;
}

void show_notification(const std::string& app_name, const std::string& title, const std::string& message) {
    std::string ps_script = 
        "[System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms') | Out-Null\n"
        "$notify = New-Object System.Windows.Forms.NotifyIcon\n"
        "$notify.Icon = [System.Drawing.SystemIcons]::Information\n"
        "$notify.Visible = $true\n"
        "$notify.BalloonTipTitle = '" + title + "'\n"
        "$notify.BalloonTipText = '" + message + "'\n"
        "$notify.BalloonTipIcon = 'Info'\n"
        "$notify.ShowBalloonTip(5000)\n"
        "Start-Sleep -Seconds 5\n"
        "$notify.Dispose()\n";
    
    std::string temp_ps1 = std::string(std::getenv("TEMP")) + "\\notify_" + generate_uuid() + ".ps1";
    std::ofstream file(temp_ps1);
    file << ps_script;
    file.close();
    
    std::string cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + temp_ps1 + "\"";
    exec_command(cmd);
    
    try { fs::remove(temp_ps1); } catch (...) {}
    
    std::cout << "OK:Notification sent" << std::endl;
}

void show_message(const std::string& title, const std::string& text) {
    MessageBoxA(nullptr, text.c_str(), title.c_str(), MB_OK | MB_ICONINFORMATION);
    std::cout << "OK:Message shown" << std::endl;
}

void run_alert(const std::string& image_b64, const std::string& sound_b64, int duration) {
    std::string temp_dir = std::string(std::getenv("TEMP")) + "\\alert_" + generate_uuid();
    fs::create_directories(temp_dir);
    
    std::thread sound_thread, image_thread;
    
    if (!sound_b64.empty()) {
        std::string sound_path = temp_dir + "\\sound.wav";
        std::vector<unsigned char> data = base64_decode(sound_b64);
        std::ofstream f(sound_path, std::ios::binary);
        f.write((char*)data.data(), data.size());
        f.close();
        
        sound_thread = std::thread([sound_path]() {
            PlaySoundA(sound_path.c_str(), NULL, SND_FILENAME | SND_SYNC);
        });
    }

    if (!image_b64.empty()) {
        std::string image_path = temp_dir + "\\image.png"; 
        std::vector<unsigned char> data = base64_decode(image_b64);
        std::ofstream f(image_path, std::ios::binary);
        f.write((char*)data.data(), data.size());
        f.close();
        
        image_thread = std::thread([image_path]() {
            ShellExecuteA(NULL, "open", image_path.c_str(), NULL, NULL, SW_MAXIMIZE);
        });
    }

    std::this_thread::sleep_for(std::chrono::seconds(duration));
    
    if (sound_thread.joinable()) { PlaySoundA(NULL, 0, 0); sound_thread.detach(); }
    if (image_thread.joinable()) image_thread.detach();
    
    std::cout << "OK:Alert executed" << std::endl;
}

int main(int argc, char* argv[]) {
    // Anti-debug check
    if (Obf::IsDbg()) return 0;
    
    HWND console = GetConsoleWindow();
    if (console) ShowWindow(console, SW_HIDE);
    
    if (argc < 2) {
        std::cout << "Usage: notify --notify <app> <title> <message>" << std::endl;
        std::cout << "       notify --message <title> <text>" << std::endl;
        std::cout << "       notify --alert <duration> [image_b64] [sound_b64]" << std::endl;
        return 1;
    }
    
    std::string action = argv[1];
    
    if (action == "--notify" && argc >= 5) {
        show_notification(argv[2], argv[3], argv[4]);
    } else if (action == "--message" && argc >= 4) {
        show_message(argv[2], argv[3]);
    } else if (action == "--alert" && argc >= 3) {
        int duration = std::stoi(argv[2]);
        std::string image_b64 = argc >= 4 ? argv[3] : "";
        std::string sound_b64 = argc >= 5 ? argv[4] : "";
        run_alert(image_b64, sound_b64, duration);
    }
    
    return 0;
}
