"""Parser process entry point: scrubbed environment, bounded resources, no network."""

import codecs
import ctypes
import errno
import json
import resource
import sys

# Load all parser code before Linux denies further file opening.
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_profile import InvalidContent, validate


def isolate(output_limit=4096):
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (output_limit, output_limit))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if sys.platform == "linux":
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
            raise RuntimeError("sandbox unavailable")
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
                number = lib.seccomp_syscall_resolve_name(name.encode())
                if (
                    number >= 0
                    and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, number, 0) != 0
                ):
                    raise RuntimeError("sandbox unavailable")
            if lib.seccomp_load(ctx) != 0:
                raise RuntimeError("sandbox unavailable")
        finally:
            lib.seccomp_release(ctx)
    else:
        raise RuntimeError("sandbox unavailable")


def main():
    try:
        # Trusted codec modules must load before new file opening is denied.
        for encoding in ("utf-8-sig", "utf-8", "ascii"):
            codecs.lookup(encoding)
        isolate()
        data = sys.stdin.buffer.read(10_000_001)
        if len(data) > 10_000_000:
            raise InvalidContent("validation_resource_limit")
        validate(data, sys.argv[1])
        result = {"reason": None}
    except InvalidContent as exc:
        result = {"reason": exc.reason}
    except (MemoryError, RecursionError):
        result = {"reason": "validation_resource_limit"}
    except Exception:
        result = {"reason": "malformed_content"}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
