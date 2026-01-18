# Remka Crypto Module for Python
# Shared encryption/decryption for server-side

import hashlib
import os
from typing import Optional

# Master key (must match C++ side)
MASTER_KEY = "iausdfgawiIUIIIiausdfgawiIUIII00"  # 32 bytes
AUTH_PHRASE = "imratkilyfi"

def bytes_to_hex(data: bytes) -> str:
    return data.hex()

def hex_to_bytes(hex_str: str) -> bytes:
    return bytes.fromhex(hex_str)

def generate_iv() -> bytes:
    return os.urandom(16)

def xor_encrypt(data: bytes, key: bytes) -> bytes:
    """XOR encryption/decryption (symmetric)"""
    result = bytearray(len(data))
    key_len = len(key)
    for i, byte in enumerate(data):
        result[i] = byte ^ key[i % key_len]
    return bytes(result)

def encrypt(plaintext: str) -> str:
    """Encrypt string and return hex format: IV:CIPHERTEXT"""
    iv = generate_iv()
    combined_key = (MASTER_KEY.encode() + iv)
    encrypted = xor_encrypt(plaintext.encode(), combined_key)
    return bytes_to_hex(iv) + ":" + bytes_to_hex(encrypted)

def decrypt(ciphertext: str) -> Optional[str]:
    """Decrypt hex string"""
    try:
        parts = ciphertext.split(":")
        if len(parts) != 2 or len(parts[0]) != 32:
            return None
        
        iv = hex_to_bytes(parts[0])
        encrypted = hex_to_bytes(parts[1])
        
        combined_key = (MASTER_KEY.encode() + iv)
        decrypted = xor_encrypt(encrypted, combined_key)
        return decrypted.decode('utf-8')
    except Exception:
        return None

def get_auth_token() -> str:
    """Generate auth token (encrypted AUTH_PHRASE)"""
    return encrypt(AUTH_PHRASE)

def validate_auth(token: str) -> bool:
    """Validate auth token"""
    decrypted = decrypt(token)
    return decrypted == AUTH_PHRASE

def encrypt_message(json_str: str) -> str:
    """Encrypt JSON message for WebSocket"""
    return encrypt(json_str)

def decrypt_message(encrypted: str) -> Optional[str]:
    """Decrypt JSON message from WebSocket"""
    return decrypt(encrypted)
