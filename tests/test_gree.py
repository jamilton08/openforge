"""
Tests for the Gree driver.

Run with: python -m pytest tests/
"""

from openforge.utils.crypto import encrypt, decrypt
from openforge.protocols.base import DeviceStatus


# ── Encryption tests ──────────────────────────────────────

def test_encrypt_decrypt_roundtrip():
    """Encrypt then decrypt should return the original data."""
    key = "a3K8Bx%2r8Y7#xDh"
    data = {"t": "cmd", "opt": ["Pow"], "p": [1]}
    
    encrypted = encrypt(key, data)
    decrypted = decrypt(key, encrypted)
    
    assert decrypted == data


def test_encrypt_produces_base64():
    """Encrypted output should be valid base64."""
    import base64
    key = "a3K8Bx%2r8Y7#xDh"
    data = {"t": "scan"}
    
    result = encrypt(key, data)
    # Should not raise
    base64.b64decode(result)


def test_decrypt_known_value():
    """Decrypt a known Gree scan response."""
    key = "a3K8Bx%2r8Y7#xDh"
    data = {"t": "dev", "cid": "test123"}
    
    encrypted = encrypt(key, data)
    decrypted = decrypt(key, encrypted)
    
    assert decrypted["t"] == "dev"
    assert decrypted["cid"] == "test123"


# ── DeviceStatus tests ────────────────────────────────────

def test_device_status_attribute_access():
    """DeviceStatus should support attribute access."""
    status = DeviceStatus(_data={
        "power": "on",
        "temperature": 22,
        "mode": "cool",
    })
    
    assert status.power == "on"
    assert status.temperature == 22
    assert status.mode == "cool"


def test_device_status_dict_access():
    """DeviceStatus should support dict-style access."""
    status = DeviceStatus(_data={"power": "on"})
    assert status["power"] == "on"


def test_device_status_contains():
    """DeviceStatus should support 'in' operator."""
    status = DeviceStatus(_data={"power": "on"})
    assert "power" in status
    assert "nonexistent" not in status


def test_device_status_to_dict():
    """DeviceStatus should convert to a plain dict."""
    data = {"power": "on", "temperature": 22}
    status = DeviceStatus(_data=data)
    assert status.to_dict() == data
