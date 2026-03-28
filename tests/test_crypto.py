"""
Tests for OpenForge crypto utilities.
These tests don't require any hardware — they verify the encryption layer.
"""

from openforge.utils.crypto import (
    aes_ecb_encrypt,
    aes_ecb_decrypt,
    encrypt_payload,
    decrypt_payload,
    pkcs7_pad,
    pkcs7_unpad,
)


GREE_DEFAULT_KEY = "a3K8Bx%2r8Y7#xDh"


def test_pkcs7_pad():
    data = b"hello"  # 5 bytes → pad to 16 with 11 bytes of 0x0b
    padded = pkcs7_pad(data)
    assert len(padded) == 16
    assert padded[-1] == 11


def test_pkcs7_unpad():
    padded = b"hello" + bytes([11] * 11)
    assert pkcs7_unpad(padded) == b"hello"


def test_encrypt_decrypt_roundtrip():
    key = GREE_DEFAULT_KEY
    plaintext = '{"t":"scan"}'

    encrypted = aes_ecb_encrypt(key, plaintext)
    decrypted = aes_ecb_decrypt(key, encrypted)

    assert decrypted == plaintext


def test_payload_roundtrip():
    key = GREE_DEFAULT_KEY
    payload = {"t": "bind", "mac": "f4911e7f1234", "uid": 0}

    encrypted = encrypt_payload(key, payload)
    decrypted = decrypt_payload(key, encrypted)

    assert decrypted == payload


def test_encrypt_produces_base64():
    encrypted = aes_ecb_encrypt(GREE_DEFAULT_KEY, "test")
    # Base64 only contains these characters
    import base64
    base64.b64decode(encrypted)  # should not raise


def test_different_keys_produce_different_output():
    plaintext = '{"t":"cmd"}'
    enc1 = aes_ecb_encrypt("a3K8Bx%2r8Y7#xDh", plaintext)
    enc2 = aes_ecb_encrypt("jR9g3kL2mN8pQ5wx", plaintext)
    assert enc1 != enc2
