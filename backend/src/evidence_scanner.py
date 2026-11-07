"""Bounded ClamAV streaming; no response except explicit OK establishes clean."""

import re
import socket
import struct
import time

from src.intake_storage import FILE_LIMIT


class ScanFailure(Exception):
    def __init__(self, reason):
        self.reason = reason


def scan(stream, host, port, deadline, metadata=False):
    def remaining():
        value = deadline - time.monotonic()
        if value <= 0:
            raise TimeoutError
        return value

    try:
        with socket.create_connection(
            (host, port), timeout=min(5, remaining())
        ) as conn:
            conn.settimeout(remaining())
            conn.sendall(b"zINSTREAM\0")
            size = 0
            stream.seek(0)
            while data := stream.read(65536):
                size += len(data)
                if size > FILE_LIMIT:
                    raise ScanFailure("storage_integrity")
                conn.settimeout(remaining())
                conn.sendall(struct.pack("!I", len(data)) + data)
            conn.sendall(b"\0\0\0\0")
            result = bytearray()
            while b"\0" not in result:
                conn.settimeout(remaining())
                data = conn.recv(1024)
                if not data or len(result) + len(data) > 4096:
                    raise ScanFailure("scanner_error")
                result.extend(data)
            if result == b"stream: OK\0":
                stream.seek(0)
                return scanner_version(host, port, deadline) if metadata else None
            if result.startswith(b"stream: ") and result.endswith(b" FOUND\0"):
                raise ScanFailure("malware_detected")
            raise ScanFailure("scanner_error")
    except (OSError, TimeoutError):
        raise ScanFailure("scanner_unavailable") from None


def scanner_version(host, port, deadline):
    """Optional sanitized engine/signature provenance; never return raw scan names."""
    try:
        timeout = min(1, max(0.01, deadline - time.monotonic()))
        with socket.create_connection((host, port), timeout=timeout) as conn:
            conn.settimeout(timeout)
            conn.sendall(b"zVERSION\0")
            value = conn.recv(256).rstrip(b"\0\r\n").decode("ascii")
            if re.fullmatch(r"ClamAV [A-Za-z0-9 ./_:()+-]{1,190}", value):
                return value
    except (OSError, UnicodeError):
        pass
    return None
