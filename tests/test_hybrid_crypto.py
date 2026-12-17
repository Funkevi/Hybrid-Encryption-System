"""Tests for the RSA-2048 + AES-256-GCM hybrid encryption core.

Run with:  python -m pytest -v tests
Each test uses a fresh key pair in a temporary folder, so no real keys are touched.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crypto_utils import HybridCrypto  # noqa: E402

RSA_CIPHERTEXT_LEN = 256  # RSA-2048 output is always 256 bytes
NONCE_LEN = 12            # 96-bit GCM nonce
TAG_LEN = 16              # 128-bit GCM authentication tag
HEADER_LEN = 4 + RSA_CIPHERTEXT_LEN + NONCE_LEN


@pytest.fixture
def crypto(tmp_path):
    c = HybridCrypto(keys_dir=str(tmp_path / "keys"))
    assert c.generate_rsa_keys()
    return c


def _write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


@pytest.mark.parametrize("size", [0, 1, 1024, 5 * 1024 * 1024])
def test_round_trip_restores_exact_bytes(crypto, tmp_path, size):
    data = (bytes(range(256)) * (size // 256 + 1))[:size]
    src = _write(tmp_path / "plain.bin", data)
    enc, dec = tmp_path / "plain.bin.enc", tmp_path / "plain.out"

    assert crypto.encrypt_file(str(src), str(enc))
    assert crypto.decrypt_file(str(enc), str(dec))
    assert dec.read_bytes() == data


def test_file_format_matches_specification(crypto, tmp_path):
    data = b"A" * 1000
    src = _write(tmp_path / "f.txt", data)
    enc = tmp_path / "f.enc"
    assert crypto.encrypt_file(str(src), str(enc))

    blob = enc.read_bytes()
    assert int.from_bytes(blob[:4], "big") == RSA_CIPHERTEXT_LEN
    assert len(blob) == HEADER_LEN + len(data) + TAG_LEN


def test_same_file_encrypts_differently_each_time(crypto, tmp_path):
    src = _write(tmp_path / "f.txt", b"same input")
    a, b = tmp_path / "a.enc", tmp_path / "b.enc"
    assert crypto.encrypt_file(str(src), str(a))
    assert crypto.encrypt_file(str(src), str(b))
    # Fresh AES key and nonce per file: no two ciphertexts match
    assert a.read_bytes() != b.read_bytes()


def test_tampered_ciphertext_is_rejected(crypto, tmp_path):
    src = _write(tmp_path / "f.txt", b"integrity matters")
    enc, dec = tmp_path / "f.enc", tmp_path / "f.out"
    assert crypto.encrypt_file(str(src), str(enc))

    blob = bytearray(enc.read_bytes())
    blob[HEADER_LEN] ^= 0x01  # flip one bit of the encrypted data
    enc.write_bytes(bytes(blob))

    assert not crypto.decrypt_file(str(enc), str(dec))
    assert not dec.exists()


def test_tampered_nonce_is_rejected(crypto, tmp_path):
    src = _write(tmp_path / "f.txt", b"nonce is authenticated too")
    enc, dec = tmp_path / "f.enc", tmp_path / "f.out"
    assert crypto.encrypt_file(str(src), str(enc))

    blob = bytearray(enc.read_bytes())
    blob[4 + RSA_CIPHERTEXT_LEN] ^= 0x01
    enc.write_bytes(bytes(blob))

    assert not crypto.decrypt_file(str(enc), str(dec))


def test_wrong_private_key_cannot_decrypt(crypto, tmp_path):
    src = _write(tmp_path / "f.txt", b"for the right recipient only")
    enc, dec = tmp_path / "f.enc", tmp_path / "f.out"
    assert crypto.encrypt_file(str(src), str(enc))

    other = HybridCrypto(keys_dir=str(tmp_path / "other_keys"))
    assert other.generate_rsa_keys()
    assert not other.decrypt_file(str(enc), str(dec))


def test_truncated_file_is_rejected(crypto, tmp_path):
    enc, dec = tmp_path / "short.enc", tmp_path / "f.out"
    enc.write_bytes(b"\x00\x00")
    assert not crypto.decrypt_file(str(enc), str(dec))


def test_encrypt_for_another_recipient(crypto, tmp_path):
    recipient = HybridCrypto(keys_dir=str(tmp_path / "recipient"))
    assert recipient.generate_rsa_keys()

    src = _write(tmp_path / "f.txt", b"cross-system transfer")
    enc, dec = tmp_path / "f.enc", tmp_path / "f.out"
    assert crypto.encrypt_file_with_public_key(
        str(src), str(enc), str(recipient.public_key_path)
    )
    assert not crypto.decrypt_file(str(enc), str(tmp_path / "x.out"))
    assert recipient.decrypt_file(str(enc), str(dec))
    assert dec.read_bytes() == b"cross-system transfer"
