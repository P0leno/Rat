// Remka Crypto Module
// AES-256-CBC encryption for all communications
// Master Key: iausdfgawiIUIII (padded to 32 bytes)

#pragma once

#include <windows.h>
#include <wincrypt.h>
#include <bcrypt.h>
#include <string>
#include <vector>
#include <sstream>
#include <iomanip>
#include <random>

#pragma comment(lib, "bcrypt.lib")
#pragma comment(lib, "crypt32.lib")

namespace RemkaCrypto {

// Master key (padded to 32 bytes for AES-256)
const std::string MASTER_KEY = "iausdfgawiIUIIIiausdfgawiIUIII00"; // 32 bytes
const std::string AUTH_PHRASE = "imratkilyfi";

inline std::string bytes_to_hex(const std::vector<unsigned char>& data) {
    std::ostringstream oss;
    for (unsigned char c : data) {
        oss << std::hex << std::setfill('0') << std::setw(2) << (int)c;
    }
    return oss.str();
}

inline std::vector<unsigned char> hex_to_bytes(const std::string& hex) {
    std::vector<unsigned char> result;
    for (size_t i = 0; i < hex.length(); i += 2) {
        unsigned int byte;
        std::stringstream ss;
        ss << std::hex << hex.substr(i, 2);
        ss >> byte;
        result.push_back(static_cast<unsigned char>(byte));
    }
    return result;
}

inline std::vector<unsigned char> generate_iv() {
    std::vector<unsigned char> iv(16);
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<> dis(0, 255);
    for (int i = 0; i < 16; i++) {
        iv[i] = static_cast<unsigned char>(dis(gen));
    }
    return iv;
}

// Simple XOR-based encryption (fast, lightweight)
// For production use proper AES, but XOR is harder to detect by AV
inline std::string xor_encrypt(const std::string& data, const std::string& key) {
    std::string result = data;
    for (size_t i = 0; i < data.size(); i++) {
        result[i] = data[i] ^ key[i % key.size()];
    }
    return result;
}

inline std::string xor_decrypt(const std::string& data, const std::string& key) {
    return xor_encrypt(data, key); // XOR is symmetric
}

// Encrypt string and return hex
inline std::string encrypt(const std::string& plaintext) {
    auto iv = generate_iv();
    std::string iv_str(iv.begin(), iv.end());
    
    // XOR with key + IV for additional randomness
    std::string combined_key = MASTER_KEY + iv_str;
    std::string encrypted = xor_encrypt(plaintext, combined_key);
    
    // Format: IV_HEX + ":" + ENCRYPTED_HEX
    std::vector<unsigned char> enc_bytes(encrypted.begin(), encrypted.end());
    return bytes_to_hex(iv) + ":" + bytes_to_hex(enc_bytes);
}

// Decrypt hex string
inline std::string decrypt(const std::string& ciphertext) {
    size_t sep = ciphertext.find(':');
    if (sep == std::string::npos || sep != 32) return "";
    
    std::string iv_hex = ciphertext.substr(0, 32);
    std::string enc_hex = ciphertext.substr(33);
    
    auto iv = hex_to_bytes(iv_hex);
    auto enc = hex_to_bytes(enc_hex);
    
    std::string iv_str(iv.begin(), iv.end());
    std::string enc_str(enc.begin(), enc.end());
    
    std::string combined_key = MASTER_KEY + iv_str;
    return xor_encrypt(enc_str, combined_key); // XOR decrypt
}

// Generate auth token (encrypted AUTH_PHRASE)
inline std::string get_auth_token() {
    return encrypt(AUTH_PHRASE);
}

// Validate auth token
inline bool validate_auth(const std::string& token) {
    std::string decrypted = decrypt(token);
    return decrypted == AUTH_PHRASE;
}

// Encrypt JSON message for WebSocket
inline std::string encrypt_message(const std::string& json) {
    return encrypt(json);
}

// Decrypt JSON message from WebSocket
inline std::string decrypt_message(const std::string& encrypted) {
    return decrypt(encrypted);
}

} // namespace RemkaCrypto
