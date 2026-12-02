"""Fail-closed Linux task subprocess restrictions; no provider secrets enter this process."""

import ctypes
import errno
import os
import sys


def restrict():
    if sys.platform != "linux":
        raise RuntimeError("Linux isolation required")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "no_new_privs")

    class Ruleset(ctypes.Structure):
        _fields_ = [("handled_access_fs", ctypes.c_uint64)]

    class PathRule(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]

    abi = libc.syscall(444, 0, 0, 1)
    if abi < 1:
        raise RuntimeError("Landlock unavailable; refusing task command")
    mask = (1 << (15 if abi >= 3 else 14 if abi >= 2 else 13)) - 1
    attr = Ruleset(mask)
    ruleset = libc.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    if ruleset < 0:
        raise OSError(ctypes.get_errno(), "landlock_create_ruleset")
    try:
        for name, access in [
            ("/usr", 13),
            ("/lib", 13),
            ("/lib64", 13),
            ("/bin", 13),
            ("/sbin", 13),
            ("/etc", 13),
            ("/workspace", mask),
            ("/runtime", mask),
            ("/tmp", mask),
            ("/dev/null", 6),
            ("/dev/urandom", 4),
            ("/dev/shm", mask),
        ]:
            if not os.path.exists(name):
                continue
            fd = os.open(name, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = PathRule(access, fd)
                if libc.syscall(445, ruleset, 1, ctypes.byref(rule), 0) < 0:
                    raise OSError(ctypes.get_errno(), "landlock_add_rule")
            finally:
                os.close(fd)
        if libc.syscall(446, ruleset, 0) < 0:
            raise OSError(ctypes.get_errno(), "landlock_restrict_self")
    finally:
        os.close(ruleset)
    sec = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    sec.seccomp_init.argtypes = [ctypes.c_uint32]
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sec.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    sec.seccomp_load.argtypes = [ctypes.c_void_p]
    sec.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = sec.seccomp_init(0x7FFF0000)
    if not ctx:
        raise RuntimeError("seccomp_init failed")
    try:
        for name in [
            "socket",
            "socketpair",
            "connect",
            "ptrace",
            "process_vm_readv",
            "process_vm_writev",
            "mount",
            "unshare",
            "setns",
            "setsid",
            "setpgid",
            "kill",
            "tkill",
            "tgkill",
            "io_uring_setup",
            "io_uring_enter",
            "io_uring_register",
            "pidfd_getfd",
            "open_by_handle_at",
            "bpf",
        ]:
            number = sec.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and sec.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, number, 0) != 0:
                raise RuntimeError("seccomp rule failed")
        if sec.seccomp_load(ctx) != 0:
            raise RuntimeError("seccomp_load failed")
    finally:
        sec.seccomp_release(ctx)


def main():
    restrict()
    os.execve("/bin/sh", ["sh", "-c", sys.argv[1]], dict(os.environ))


if __name__ == "__main__":
    main()
