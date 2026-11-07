"""Demo-only evidence inventory/removal helper inside verified project mounts."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from pathlib import Path

from localdev.demo import Refusal, _replace_private, read_claim, read_journal
from localdev.manage import PRIVATE

ROOTS = {"quarantine": Path("/scan/quarantine"), "evidence": Path("/scan/evidence")}
JOURNAL = "evidence-reset.json"
UUID_PATTERN = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
)
FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def scan(roots):
    result = []
    for kind, path in roots.items():
        root = os.open(path, FLAGS)
        try:
            if not os.listdir(root):
                continue
            if os.listdir(root) != ["owner-intake"]:
                raise Refusal("unattributable evidence")
            top = os.open("owner-intake", FLAGS, dir_fd=root)
            try:
                if not os.listdir(top):
                    continue
                if os.listdir(top) != ["v1"]:
                    raise Refusal("unattributable layout")
                base = os.open("v1", FLAGS, dir_fd=top)
            finally:
                os.close(top)
            try:
                for name in sorted(os.listdir(base)):
                    if not UUID_PATTERN.fullmatch(name):
                        raise Refusal("unattributable attempt")
                    folder = os.open(name, FLAGS, dir_fd=base)
                    try:
                        for entry in sorted(os.listdir(folder)):
                            if entry != "manifest.json" and not UUID_PATTERN.fullmatch(
                                entry
                            ):
                                raise Refusal("unattributable file")
                            fd = os.open(
                                entry, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=folder
                            )
                            try:
                                info = os.fstat(fd)
                                if not stat.S_ISREG(info.st_mode):
                                    raise Refusal("unsafe evidence")
                                digest = hashlib.sha256()
                                while data := os.read(fd, 65536):
                                    digest.update(data)
                                result.append(
                                    dict(
                                        volume=kind,
                                        attempt=name,
                                        file=entry,
                                        size=info.st_size,
                                        sha256=digest.hexdigest(),
                                    )
                                )
                            finally:
                                os.close(fd)
                    finally:
                        os.close(folder)
            finally:
                os.close(base)
        finally:
            os.close(root)
    return result


def prepare(private, roots):
    claim = read_claim(private)
    journal = read_journal(private)
    if not journal or journal["phase"] != "quiescing":
        raise Refusal("evidence journal order")
    entries = scan(roots)
    known_path = private / "evidence-attempts.json"
    if known_path.is_symlink() or not known_path.is_file():
        raise Refusal("attempt inventory")
    known = json.loads(known_path.read_text())
    if known.get("token") != claim.token or any(
        e["attempt"] not in known.get("attempts", []) for e in entries
    ):
        raise Refusal("unattributable attempt")
    for root in roots.values():
        base = root / "owner-intake" / "v1"
        if base.exists():
            if any(folder.name not in known["attempts"] for folder in base.iterdir()):
                raise Refusal("unattributable empty attempt")
    _replace_private(private / JOURNAL, dict(token=claim.token, entries=entries))
    return len(entries)


def remove(private, roots, fault=None):
    # Own every fixed root before inspecting or unlinking anything. Readers and
    # writers use the same root flock; failure leaves all evidence unchanged.
    with ExitStack() as locks:
        for kind in sorted(roots):
            fd = os.open(roots[kind], FLAGS)
            locks.callback(os.close, fd)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Refusal("active evidence reader or writer") from None
        return _remove(private, roots, fault)


def _remove(private, roots, fault=None):
    claim = read_claim(private)
    journal = read_journal(private)
    if not journal or journal["phase"] != "removing-files":
        raise Refusal("evidence removal order")
    path = private / JOURNAL
    if path.is_symlink() or not path.is_file():
        raise Refusal("evidence journal")
    saved = json.loads(path.read_text())
    if set(saved) != {"token", "entries"} or saved["token"] != claim.token:
        raise Refusal("evidence claim")
    actual = scan(roots)
    # No path from the journal is used before strict generated-name validation.
    if any(item not in saved["entries"] for item in actual):
        raise Refusal("evidence changed")
    for index, item in enumerate(actual):
        root = os.open(roots[item["volume"]], FLAGS)
        handles = [root]
        try:
            for part in ("owner-intake", "v1", item["attempt"]):
                handles.append(os.open(part, FLAGS, dir_fd=handles[-1]))
            os.unlink(item["file"], dir_fd=handles[-1])
            os.fsync(handles[-1])
            if fault:
                fault(index)
        finally:
            for fd in reversed(handles):
                os.close(fd)
    if scan(roots):
        raise Refusal("evidence appeared")
    for root in roots.values():
        rootfd = os.open(root, FLAGS)
        try:
            try:
                top = os.open("owner-intake", FLAGS, dir_fd=rootfd)
            except FileNotFoundError:
                continue
            try:
                try:
                    base = os.open("v1", FLAGS, dir_fd=top)
                except FileNotFoundError:
                    base = None
                try:
                    for name in os.listdir(base) if base is not None else []:
                        if not UUID_PATTERN.fullmatch(name):
                            raise Refusal("unexpected directory")
                        os.rmdir(name, dir_fd=base)
                    if base is not None:
                        os.fsync(base)
                finally:
                    if base is not None:
                        os.close(base)
                if base is not None:
                    os.rmdir("v1", dir_fd=top)
                os.fsync(top)
            finally:
                os.close(top)
            os.rmdir("owner-intake", dir_fd=rootfd)
            os.fsync(rootfd)
        finally:
            os.close(rootfd)
    return len(actual)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["count", "prepare", "remove"])
    args = parser.parse_args()
    try:
        if args.operation == "count":

            def fail(error):
                raise error

            print(
                sum(
                    len(d) + len(f)
                    for root in ROOTS.values()
                    for _, d, f in os.walk(root, onerror=fail)
                )
            )
        elif args.operation == "prepare":
            print(prepare(PRIVATE, ROOTS))
        else:
            print(remove(PRIVATE, ROOTS))
    except Exception:
        print("Evidence operation refused")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
