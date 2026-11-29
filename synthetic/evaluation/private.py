"""Owner-only run storage, separate from immutable sealed inputs."""

import json
import os
import re
import secrets
import stat
from pathlib import Path

from synthetic.evaluation import EvaluationError

REPO = Path(__file__).resolve().parents[2]


def _ancestors(path):
    for item in [*reversed(path.parents), path]:
        if os.path.lexists(item) and item.is_symlink():
            raise EvaluationError("unsafe_symlink")


def guard_root(root, *, forbidden=(), create=False):
    """Reject unsafe paths without changing existing permissions or following links."""
    root = Path(os.path.abspath(Path(root).expanduser()))
    _ancestors(root)
    resolved = root.resolve()
    for other in (REPO, *forbidden):
        other = Path(other).expanduser().resolve()
        if resolved == other or resolved.is_relative_to(other) or other.is_relative_to(resolved):
            raise EvaluationError("unsafe_run_placement")
    if not root.exists():
        if not create or not root.parent.is_dir():
            raise EvaluationError("run_root_missing")
        root.mkdir(mode=0o700)
    if not root.is_dir():
        raise EvaluationError("unsafe_file_type")
    for path in (root, *root.rglob("*")):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise EvaluationError("unsafe_symlink")
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise EvaluationError("unsafe_permissions")
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise EvaluationError("unsafe_file_type")
    return root


def compose_boundaries():
    """Boundaries from maintained Compose files; actual container inspection is separate."""
    sources = []
    for compose in REPO.glob("compose*.yaml"):
        text = compose.read_text()
        values = re.findall(r"context: (\S+)", text) + re.findall(r"^    build: (\S+)$", text, re.M)
        values += re.findall(r"source: (\S+)", text)
        values += re.findall(r"^\s+- ([./~$][^\s:]*):/", text, re.M)
        for value in values:
            match = re.fullmatch(r"\$\{(\w+):-([^}]*)\}", value)
            if match:
                value = os.environ.get(match[1]) or match[2]
            if "$" in value:
                raise EvaluationError("unresolved_compose_boundary")
            path = Path(value).expanduser()
            sources.append((path if path.is_absolute() else REPO / path).resolve())
    return sources


class PrivateStore:
    """One-level immutable artifacts. Exclusive creation prevents clobbering evidence."""

    def __init__(self, root, *, forbidden=(), create=False):
        self.forbidden = tuple(forbidden)
        self.root = guard_root(root, forbidden=self.forbidden, create=create)

    def _directory(self):
        guard_root(self.root, forbidden=self.forbidden)
        return os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

    @staticmethod
    def _name(name):
        if not name or Path(name).name != name or name in {".", ".."}:
            raise EvaluationError("invalid_artifact_name")

    def write(self, name, value):
        self._name(name)
        data = canonical(value)
        directory = self._directory()
        temporary = ".tmp-" + secrets.token_hex(16)
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            os.fsync(directory)
        except FileExistsError:
            raise EvaluationError("artifact_exists") from None
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass
            os.close(directory)

    def put(self, name, value):
        if (self.root / name).exists():
            if canonical(self.read(name)) != canonical(value):
                raise EvaluationError("artifact_content_conflict")
            return False
        self.write(name, value)
        return True

    def read(self, name):
        self._name(name)
        directory = self._directory()
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
            with os.fdopen(fd, "rb") as handle:
                if os.fstat(handle.fileno()).st_size > 16 * 1024 * 1024:
                    raise EvaluationError("artifact_too_large")
                return json.load(handle)
        finally:
            os.close(directory)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
