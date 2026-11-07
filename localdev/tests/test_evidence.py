"""Contained evidence reset with interruptions and neighbor sentinels."""

import json
from uuid import uuid4

import pytest
from localdev.demo import CLAIM, JOURNAL, Refusal
from localdev.evidence import JOURNAL as EVIDENCE_JOURNAL
from localdev.evidence import prepare, remove, scan


def setup(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    token = "a" * 64
    (private / CLAIM).write_text(
        json.dumps(dict(token=token, cluster_identifier="123"))
    )
    (private / JOURNAL).write_text(
        json.dumps(dict(phase="quiescing", services=["api"], unrelated_accounts=0))
    )
    roots = {kind: tmp_path / kind for kind in ("quarantine", "evidence")}
    for root in roots.values():
        root.mkdir()
    attempt = str(uuid4())
    folder = roots["quarantine"] / "owner-intake" / "v1" / attempt
    folder.mkdir(parents=True)
    for _ in range(2):
        (folder / str(uuid4())).write_bytes(b"synthetic")
    (private / "evidence-attempts.json").write_text(
        json.dumps(dict(token=token, attempts=[attempt]))
    )
    for path in private.iterdir():
        path.chmod(0o600)
    return private, roots, folder


@pytest.mark.parametrize("stop_at", [0, 1])
def test_interruption_and_neighbor_containment(tmp_path, stop_at):
    private, roots, folder = setup(tmp_path)
    neighbor = tmp_path / "neighbor"
    neighbor.mkdir()
    sentinel = neighbor / "sentinel"
    sentinel.write_bytes(b"keep")
    assert prepare(private, roots) == 2
    journal = json.loads((private / JOURNAL).read_text())
    journal["phase"] = "removing-files"
    (private / JOURNAL).write_text(json.dumps(journal))

    def stop(index):
        if index == stop_at:
            raise RuntimeError("interrupted")

    with pytest.raises(RuntimeError):
        remove(private, roots, stop)
    assert len(scan(roots)) == 1 - stop_at
    assert remove(private, roots) == 1 - stop_at
    assert remove(private, roots) == 0
    assert sentinel.read_bytes() == b"keep"
    assert (private / EVIDENCE_JOURNAL).exists()


def test_unknown_attempt_and_symlink_refuse(tmp_path):
    private, roots, folder = setup(tmp_path)
    (private / "evidence-attempts.json").write_text(
        json.dumps(dict(token="a" * 64, attempts=[]))
    )
    with pytest.raises(Refusal):
        prepare(private, roots)
    assert len(scan(roots)) == 2
    (folder / "bad").symlink_to(tmp_path / "outside")
    with pytest.raises(Refusal):
        scan(roots)


def test_new_file_after_inventory_keeps_fence(tmp_path):
    private, roots, folder = setup(tmp_path)
    prepare(private, roots)
    journal = json.loads((private / JOURNAL).read_text())
    journal["phase"] = "removing-files"
    (private / JOURNAL).write_text(json.dumps(journal))
    (folder / str(uuid4())).write_bytes(b"unexpected")
    with pytest.raises(Refusal):
        remove(private, roots)
    assert len(scan(roots)) == 3
    assert json.loads((private / JOURNAL).read_text())["phase"] == "removing-files"


def test_reset_refuses_live_validator_reader(tmp_path):
    import fcntl
    import os

    private, roots, folder = setup(tmp_path)
    prepare(private, roots)
    journal = json.loads((private / JOURNAL).read_text())
    journal["phase"] = "removing-files"
    (private / JOURNAL).write_text(json.dumps(journal))
    before = scan(roots)
    fd = os.open(roots["quarantine"], os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        with pytest.raises(Refusal, match="active evidence reader"):
            remove(private, roots)
        assert scan(roots) == before
    finally:
        os.close(fd)
    assert remove(private, roots) == 2
