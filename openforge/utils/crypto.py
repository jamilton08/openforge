"""
AES-128-ECB encryption utilities.

Used by Gree, and potentially other device protocols that
use AES encryption for local network communication.
"""

import base64
import json
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding


def encrypt(key: str, data: dict) -> str:
    """Encrypt a dict to a base64-encoded AES-128-ECB string.
    
    Args:
        key: 16-character encryption key
        data: Dictionary to encrypt (will be JSON-serialized)
        
    Returns:
        Base64-encoded encrypted string
    """
    plaintext = json.dumps(data).encode("utf-8")
    
    # PKCS7 pad to 16-byte boundary
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    
    # AES-128-ECB encrypt
    cipher = Cipher(algorithms.AES(key.encode("utf-8")), modes.ECB())
    encryptor = cipher.encryptor()
    encrypted = encryptor.update(padded) + encryptor.finalize()
    
    return base64.b64encode(encrypted).decode("utf-8")


def decrypt(key: str, b64_data: str) -> dict:
    """Decrypt a base64-encoded AES-128-ECB string to a dict.
    
    Args:
        key: 16-character encryption key
        b64_data: Base64-encoded encrypted string
        
    Returns:
        Decrypted dictionary
    """
    encrypted = base64.b64decode(b64_data)
    
    # AES-128-ECB decrypt
    cipher = Cipher(algorithms.AES(key.encode("utf-8")), modes.ECB())
    decryptor = cipher.decryptor()
    decrypted = decryptor.update(encrypted) + decryptor.finalize()
    
    # Remove PKCS7 padding
    unpadder = padding.PKCS7(128).unpadder()
    unpadded = unpadder.update(decrypted) + unpadder.finalize()
    
    return json.loads(unpadded.decode("utf-8"))
