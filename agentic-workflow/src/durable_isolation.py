"""Linux v3 graph policy: IPC only, no secret files, network or process access."""

import ctypes
import errno
import sys


def isolate():
    if sys.platform != "linux":
        raise RuntimeError("matching_platform_unsupported")
    try:
        # LangGraph configures callback modules lazily on first invocation.
        # Load trusted code before denying all subsequent filesystem opens.
        from langchain_core.callbacks.manager import AsyncCallbackManager

        AsyncCallbackManager.configure()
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
        lib.seccomp_attr_set.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
        lib.seccomp_load.argtypes = [ctypes.c_void_p]
        lib.seccomp_release.argtypes = [ctypes.c_void_p]
        context = lib.seccomp_init(0x7FFF0000)
        if not context:
            raise RuntimeError
        try:
            # Synchronize the filter onto the already-warmed stdin reader thread.
            # New threads inherit the filter; no thread can open secret mounts.
            if lib.seccomp_attr_set(context, 4, 1) != 0:
                raise RuntimeError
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
                    and lib.seccomp_rule_add(context, 0x50000 | errno.EPERM, number, 0)
                    != 0
                ):
                    raise RuntimeError
            if lib.seccomp_load(context) != 0:
                raise RuntimeError
        finally:
            lib.seccomp_release(context)
    except Exception:
        raise RuntimeError("matching_sandbox_unavailable") from None
