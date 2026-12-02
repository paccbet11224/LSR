"""Local credentials encrypted with current-user Windows DPAPI, never plaintext fallback."""

import ctypes
import hashlib
import json
import os
import tempfile
from ctypes import wintypes
from pathlib import Path

from lsr.errors import LSRError


class CredentialError(LSRError):
    code = "credential_error"


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".lsr-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class DataBlob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def _crypt(data: bytes, *, decrypt: bool) -> bytes:
    if os.name != "nt":
        raise CredentialError("当前系统不支持 Windows 账户加密；密钥只能用于本次启动。")
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p if decrypt else wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    function.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data)
    source = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = DataBlob()
    try:
        description = None if decrypt else "LSR local API credential"
        # UI forbidden; deliberately omit CRYPTPROTECT_LOCAL_MACHINE (use current user).
        if not function(
            ctypes.byref(source), description, None, None, None, 1, ctypes.byref(output)
        ):
            raise CredentialError("密钥加密/解密失败。请在原 Windows 账户运行，或重新填写密钥。")
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.memset(buffer, 0, ctypes.sizeof(buffer))
        if output.data:
            if decrypt:
                ctypes.memset(output.data, 0, output.size)
            kernel.LocalFree(output.data)


class CredentialStore:
    def __init__(self, path: Path):
        self.path = path

    @property
    def supported(self) -> bool:
        return os.name == "nt"

    def for_file(self, path: Path) -> "CredentialStore":
        return CredentialStore(path)

    def save(self, secret: str) -> None:
        envelope = json.dumps(
            {
                "format": "lsr-credential-v1",
                "secret": secret,
                "digest": hashlib.sha256(secret.encode()).hexdigest(),
            }
        ).encode()
        atomic_write(self.path, _crypt(envelope, decrypt=False))

    def load(self) -> str | None:
        if not self.path.exists():
            return None
        try:
            if self.path.stat().st_size > 131072:
                raise ValueError("oversized credential")
            envelope = json.loads(_crypt(self.path.read_bytes(), decrypt=True))
            secret = envelope["secret"]
            if (
                envelope["format"] != "lsr-credential-v1"
                or not isinstance(secret, str)
                or not secret
                or hashlib.sha256(secret.encode()).hexdigest() != envelope["digest"]
            ):
                raise ValueError("invalid credential envelope")
            return secret
        except CredentialError:
            raise
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise CredentialError("保存的加密密钥无法读取，请重新填写。") from exc
