# Hybrid Encryption System

**File encryption that combines RSA-2048 key exchange with AES-256-GCM authenticated encryption.**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![cryptography](https://img.shields.io/badge/library-cryptography-2b5b84)
![Tests](https://img.shields.io/badge/tests-11%20passed-2e7d32)

Asymmetric encryption is safe for sharing keys but slow for bulk data. Symmetric encryption is fast but needs a shared secret. This tool uses each where it is strongest, the same pattern used by TLS, PGP and age:

- every file is encrypted with a **fresh, random AES-256 key** in GCM mode (fast, and it detects tampering);
- that AES key is then encrypted with the recipient's **RSA-2048 public key** using **OAEP padding with SHA-256**;
- only the holder of the matching private key can recover the AES key and read the file.

---

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Encrypted file format](#encrypted-file-format)
- [Security properties and proof](#security-properties-and-proof)
- [Quick start](#quick-start)
- [Usage](#usage)
- [Running the tests](#running-the-tests)
- [Project structure](#project-structure)
- [Limitations](#limitations)

---

## Features

| Feature | Detail |
|---|---|
| Key generation | RSA-2048 key pair, public exponent 65537, private key saved as PKCS#8 PEM |
| Bulk encryption | AES-256-GCM with a random 96-bit nonce per file |
| Key wrapping | RSA-OAEP with MGF1 and SHA-256 |
| Integrity | GCM's 128-bit authentication tag rejects any modified byte |
| Cross-system sharing | Encrypt for someone else using only their public key |
| Two interfaces | Menu-driven command line (`app.py`) and a Tkinter desktop GUI (`gui.py`) with drag-and-drop |

## How it works

```
ENCRYPT                                         DECRYPT
-------                                         -------
plaintext file                                  encrypted file
   |                                               |
   |  random 256-bit AES key  +  random nonce      |  read header
   v                                               v
AES-256-GCM  ---> ciphertext + 16-byte tag      RSA-OAEP decrypt with PRIVATE key
   |                                               |  -> AES key
   |  AES key --RSA-OAEP(SHA-256)--> wrapped key   v
   |          with recipient's PUBLIC key       AES-256-GCM decrypt + verify tag
   v                                               |  (fails if anything changed)
[key length][wrapped key][nonce][ciphertext+tag]   v
                                                original plaintext
```

The AES key exists only in memory. It is never written to disk unencrypted.

## Encrypted file format

| Offset | Size | Field |
|---|---|---|
| 0 | 4 bytes | Length of the wrapped AES key, big-endian (always 256 for RSA-2048) |
| 4 | 256 bytes | AES-256 key encrypted with RSA-OAEP (SHA-256) |
| 260 | 12 bytes | GCM nonce |
| 272 | *n* + 16 bytes | AES-GCM ciphertext followed by the 16-byte authentication tag |

An encrypted file is therefore always exactly **272 + 16 = 288 bytes larger** than the original. The test suite checks this.

## Security properties and proof

Each claim below is checked by an automated test in [`tests/test_hybrid_crypto.py`](tests/test_hybrid_crypto.py):

| Property | How it is proven | Test |
|---|---|---|
| Decryption restores the exact original bytes | Round trip of 0 B, 1 B, 1 KB and 5 MB files | `test_round_trip_restores_exact_bytes` |
| Output follows the documented format | Header length is 256 and total size is header + data + tag | `test_file_format_matches_specification` |
| The same file never encrypts the same way twice | Two encryptions of one file are compared | `test_same_file_encrypts_differently_each_time` |
| Any change to the encrypted data is detected | One bit of ciphertext is flipped; decryption must fail and write nothing | `test_tampered_ciphertext_is_rejected` |
| The nonce cannot be swapped or altered | One bit of the nonce is flipped; decryption must fail | `test_tampered_nonce_is_rejected` |
| Only the right private key can decrypt | A second, unrelated key pair tries and fails | `test_wrong_private_key_cannot_decrypt` |
| Malformed input is handled safely | A 2-byte file is rejected without crashing | `test_truncated_file_is_rejected` |
| Files can be sent to another person | Encrypted with the recipient's public key; only the recipient can open it | `test_encrypt_for_another_recipient` |

Test run (Python 3.13, cryptography 51, Windows 11):

```
tests/test_hybrid_crypto.py::test_round_trip_restores_exact_bytes[0] PASSED
tests/test_hybrid_crypto.py::test_round_trip_restores_exact_bytes[1] PASSED
tests/test_hybrid_crypto.py::test_round_trip_restores_exact_bytes[1024] PASSED
tests/test_hybrid_crypto.py::test_round_trip_restores_exact_bytes[5242880] PASSED
tests/test_hybrid_crypto.py::test_file_format_matches_specification PASSED
tests/test_hybrid_crypto.py::test_same_file_encrypts_differently_each_time PASSED
tests/test_hybrid_crypto.py::test_tampered_ciphertext_is_rejected PASSED
tests/test_hybrid_crypto.py::test_tampered_nonce_is_rejected PASSED
tests/test_hybrid_crypto.py::test_wrong_private_key_cannot_decrypt PASSED
tests/test_hybrid_crypto.py::test_truncated_file_is_rejected PASSED
tests/test_hybrid_crypto.py::test_encrypt_for_another_recipient PASSED
============================= 11 passed in 5.68s ==============================
```

## Quick start

Requires Python 3.11 or newer.

```bash
git clone https://github.com/Funkevi/Hybrid-Encryption-System.git
cd Hybrid-Encryption-System
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python launcher.py        # choose the command line or the GUI
```

## Usage

### Command line

```bash
python app.py
```

```
============================================================
     HYBRID ENCRYPTION SYSTEM (RSA-2048 + AES-256-GCM)
============================================================
[MENU]
1. Generate RSA Keys (RSA-2048)
2. Encrypt File
3. Decrypt File
4. Exit
```

1. **Generate RSA Keys** creates `keys/private.pem` and `keys/public.pem`.
2. **Encrypt File** asks for an input path and writes the encrypted file.
3. **Decrypt File** asks for an encrypted file and writes the recovered original.

### Desktop GUI

```bash
python gui.py
```

The GUI generates, exports and imports keys, encrypts files (drag and drop supported) and encrypts short text.

### Sending a file to someone else

1. The recipient generates a key pair and sends you **only** `public.pem`.
2. You encrypt the file with their public key.
3. They decrypt it with their `private.pem`, which never leaves their machine.

See [`CROSS_SYSTEM.md`](CROSS_SYSTEM.md) for a step-by-step walkthrough.

## Running the tests

```bash
pip install pytest
python -m pytest -v tests
```

Every test generates throwaway keys in a temporary folder, so your own keys are never read or changed.

## Project structure

```
Hybrid-Encryption-System/
├── crypto_utils.py          # HybridCrypto: key generation, encrypt, decrypt
├── app.py                   # Menu-driven command-line interface
├── gui.py                   # Tkinter desktop interface
├── launcher.py              # Choose CLI or GUI
├── tests/
│   └── test_hybrid_crypto.py
├── CROSS_SYSTEM.md          # Sharing encrypted files between machines
├── QUICKSTART.md
└── requirements.txt
```

## Limitations

- **The private key is stored unencrypted** (PKCS#8 PEM, file mode 600). Protect it like a password; a passphrase option is planned.
- **The whole file is read into memory.** Very large files (several GB) would need a streaming mode.
- **No sender authentication.** Encryption proves who can *read* a file, not who *wrote* it. Signing with the sender's key would add that.
- **Educational project.** It uses the well-reviewed `cryptography` library and standard constructions, but it has not been independently audited.
