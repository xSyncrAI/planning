"""Private generated-key storage. No caller filename is ever a filesystem path."""

import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from src.authorization import AccessDenied

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
FILE_LIMIT = 10_000_000
TOTAL_LIMIT = 50_000_000
WIRE_LIMIT = 51_000_000
FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@contextmanager
def root_handle(path, *, create=False):
    if not path or not Path(path).is_absolute():
        raise ValueError("Explicit absolute private root required")
    # Walk from / using no-follow directory handles, including all ancestors.
    fd = os.open("/", FLAGS)
    try:
        for part in Path(path).parts[1:]:
            if part in (".", ".."):
                raise ValueError("Invalid private root")
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def directory(parent, name, *, create=False):
    if create:
        try:
            os.mkdir(name, mode=0o700, dir_fd=parent)
            os.fsync(parent)
        except FileExistsError:
            pass
    return os.open(name, FLAGS, dir_fd=parent)


def layout(fd, create=False):
    first = directory(fd, "owner-intake", create=create)
    try:
        return directory(first, "v1", create=create)
    finally:
        os.close(first)


def inventory(path):
    """Fixed-root reset inventory. Refuse unknown entries and every symlink."""
    result = []
    with root_handle(path) as root:
        names = os.listdir(root)
        if not names:
            return result
        if names != ["owner-intake"]:
            raise ValueError("Unattributable evidence")
        top = directory(root, "owner-intake")
        try:
            if not os.listdir(top):
                return result
            if os.listdir(top) != ["v1"]:
                raise ValueError("Unattributable layout")
            base = directory(top, "v1")
        finally:
            os.close(top)
        try:
            for name in sorted(os.listdir(base)):
                if not UUID_RE.fullmatch(name):
                    raise ValueError("Unattributable attempt")
                attempt = directory(base, name)
                try:
                    for entry in sorted(os.listdir(attempt)):
                        if entry != "manifest.json" and not UUID_RE.fullmatch(entry):
                            raise ValueError("Unattributable file")
                        fd = os.open(entry, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=attempt)
                        try:
                            meta = os.fstat(fd)
                            if not stat.S_ISREG(meta.st_mode):
                                raise ValueError("Not a regular evidence file")
                            h = hashlib.sha256()
                            while data := os.read(fd, 65536):
                                h.update(data)
                            result.append(
                                dict(
                                    attempt=name,
                                    file=entry,
                                    size=meta.st_size,
                                    sha256=h.hexdigest(),
                                )
                            )
                        finally:
                            os.close(fd)
                finally:
                    os.close(attempt)
        finally:
            os.close(base)
    return result


class AttemptFiles:
    def __init__(self, root, attempt, slots=20):
        self.root, self.attempt = root, str(UUID(str(attempt)))
        self.cm = root_handle(root, create=False)
        self.rootfd = self.cm.__enter__()
        self.base = self.fd = self.stream = None
        try:
            # Reset/cleanup use exclusive ownership; writers keep shared ownership.
            fcntl.flock(self.rootfd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            self.base = layout(self.rootfd, create=True)
            # Directory lock serializes capacity accounting and reservation creation.
            fcntl.flock(self.base, fcntl.LOCK_EX)
            if (
                len(os.listdir(self.base)) >= slots
                or shutil.disk_usage(root).free < WIRE_LIMIT * 2
            ):
                raise AccessDenied(503, "intake_capacity")
            os.mkdir(self.attempt, mode=0o700, dir_fd=self.base)
            os.fsync(self.base)
            self.fd = directory(self.base, self.attempt)
            fcntl.flock(self.base, fcntl.LOCK_UN)
            self.files, self.total = [], 0
            self.manifest()
        except BaseException:
            self.close()
            raise

    def manifest(self):
        data = canonical(
            dict(version=1, attempt=self.attempt, files=self.files)
        ).encode()
        fd = os.open(
            "manifest.json",
            os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW,
            0o600,
            dir_fd=self.fd,
        )
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(self.fd)
        except BaseException:
            raise

    def start(self, filename, media):
        if len(self.files) >= 10:
            raise AccessDenied(413, "intake_limit")
        fid = str(uuid4())
        fd = os.open(
            fid,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=self.fd,
        )
        self.stream = os.fdopen(fd, "wb")
        self.hash, self.size = hashlib.sha256(), 0
        self.current = dict(id=fid, filename=filename, media_type=media)

    def write(self, data):
        if self.size + len(data) > FILE_LIMIT or self.total + len(data) > TOTAL_LIMIT:
            raise AccessDenied(413, "intake_limit")
        self.stream.write(data)
        self.hash.update(data)
        self.size += len(data)
        self.total += len(data)

    def end(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
        self.stream = None
        self.files.append(
            dict(
                **self.current, byte_count=self.size, content_hash=self.hash.hexdigest()
            )
        )
        self.manifest()

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        for field in ("fd", "base"):
            fd = getattr(self, field, None)
            if fd is not None:
                os.close(fd)
                setattr(self, field, None)
        if getattr(self, "cm", None):
            self.cm.__exit__(None, None, None)
            self.cm = None


def remove_attempt(root, attempt):
    """Caller has DB cleanup ownership; refuse while any writer holds root."""
    name = str(UUID(str(attempt)))
    with root_handle(root) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            base = layout(fd)
        except FileNotFoundError:
            return
        try:
            try:
                child = directory(base, name)
            except FileNotFoundError:
                return
            try:
                entries = os.listdir(child)
                for entry in entries:
                    if entry != "manifest.json" and not UUID_RE.fullmatch(entry):
                        raise ValueError("Unattributable cleanup entry")
                    info = os.stat(entry, dir_fd=child, follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode):
                        raise ValueError("Unsafe cleanup entry")
                for entry in entries:
                    os.unlink(entry, dir_fd=child)
                os.fsync(child)
            finally:
                os.close(child)
            os.rmdir(name, dir_fd=base)
            os.fsync(base)
        finally:
            os.close(base)


def verify_bytes(stream, byte_count, content_hash):
    """Verify bounded admitted identity and rewind the same private descriptor."""
    if not 0 <= byte_count <= FILE_LIMIT or not re.fullmatch(
        r"[0-9a-f]{64}", content_hash or ""
    ):
        raise ValueError("Invalid evidence identity")
    stream.seek(0)
    digest, size = hashlib.sha256(), 0
    while data := stream.read(65536):
        size += len(data)
        if size > FILE_LIMIT:
            raise ValueError("Evidence exceeds bound")
        digest.update(data)
    if size != byte_count or digest.hexdigest() != content_hash:
        raise ValueError("Evidence identity changed")
    stream.seek(0)


@contextmanager
def admitted_reader(root, storage_key, byte_count, content_hash):
    """Internal use only after an authorized admitted-work descriptor is loaded."""
    parts = storage_key.split("/")
    if (
        len(parts) != 4
        or parts[:2] != ["owner-intake", "v1"]
        or not all(UUID_RE.fullmatch(p) for p in parts[2:])
    ):
        raise ValueError("Unattributable evidence key")
    with root_handle(root) as rootfd:
        fcntl.flock(rootfd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        base = layout(rootfd)
        try:
            attempt = directory(base, parts[2])
            try:
                fd = os.open(
                    parts[3],
                    os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                    dir_fd=attempt,
                )
            finally:
                os.close(attempt)
        finally:
            os.close(base)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("Evidence is not regular")
            verify_bytes(stream, byte_count, content_hash)
            yield stream
            verify_bytes(stream, byte_count, content_hash)


@contextmanager
def validation_snapshot(stream, byte_count, content_hash):
    """Linux sealed bytes: scanner and parser cannot see different versions."""
    fd = os.memfd_create("evidence-validation", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    with os.fdopen(fd, "w+b") as snapshot:
        verify_bytes(stream, byte_count, content_hash)
        while data := stream.read(65536):
            snapshot.write(data)
        snapshot.flush()
        verify_bytes(snapshot, byte_count, content_hash)
        fcntl.fcntl(
            fd,
            fcntl.F_ADD_SEALS,
            fcntl.F_SEAL_WRITE
            | fcntl.F_SEAL_GROW
            | fcntl.F_SEAL_SHRINK
            | fcntl.F_SEAL_SEAL,
        )
        yield snapshot
