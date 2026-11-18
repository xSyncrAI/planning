"""Credential-free, Linux-isolated PDF parser. Parent owns dispatch and cleanup."""

import codecs
import ctypes
import errno
import json
import resource
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.workflows.extraction_pdf import parse_pdf


def isolate():
    if sys.platform != "linux":
        raise RuntimeError("parser_platform_unsupported")
    for n in ("utf-8", "latin-1", "ascii", "utf-16-be"):
        codecs.lookup(n)
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7FFF0000)
    if not ctx:
        raise RuntimeError("parser_isolation_unavailable")
    try:
        for name in (
            "socket",
            "socketpair",
            "connect",
            "bind",
            "listen",
            "accept",
            "accept4",
            "open",
            "openat",
            "openat2",
            "creat",
            "unlink",
            "unlinkat",
            "mkdir",
            "mkdirat",
            "rmdir",
            "rename",
            "renameat",
            "renameat2",
            "link",
            "linkat",
            "symlink",
            "symlinkat",
            "truncate",
            "ftruncate",
            "mknod",
            "mknodat",
            "chmod",
            "fchmod",
            "fchmodat",
            "chown",
            "fchown",
            "fchownat",
            "lchown",
            "setxattr",
            "lsetxattr",
            "fsetxattr",
            "removexattr",
            "lremovexattr",
            "fremovexattr",
            "mount",
            "umount2",
            "unshare",
            "setns",
            "chroot",
            "pivot_root",
            "execve",
            "execveat",
            "fork",
            "vfork",
            "clone",
            "clone3",
            "ptrace",
            "pidfd_open",
            "pidfd_getfd",
            "process_vm_readv",
            "process_vm_writev",
            "io_uring_setup",
        ):
            num = lib.seccomp_syscall_resolve_name(name.encode())
            if (
                num >= 0
                and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, num, 0) != 0
            ):
                raise RuntimeError("parser_isolation_unavailable")
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError("parser_isolation_unavailable")
    finally:
        lib.seccomp_release(ctx)


def main():
    try:
        isolate()
        data = sys.stdin.buffer.read(10000001)
        if len(data) > 10000000:
            raise ValueError("parser_resource_limit")
        result = parse_pdf(data)
        raw = json.dumps(result).encode()
        if len(raw) > 256 * 1024:
            raise ValueError("parser_resource_limit")
        sys.stdout.buffer.write(raw)
    except ValueError as e:
        code = (
            "unsupported_layout" if str(e) == "unsupported_layout" else "parser_failed"
        )
        print(json.dumps(dict(error=code)))
    except Exception:
        print('{"error":"parser_failed"}')


if __name__ == "__main__":
    main()
