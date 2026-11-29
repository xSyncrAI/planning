import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.environment import assert_isolated


def test_private_mount_and_environment_canaries(tmp_path):
    private = tmp_path / "private"
    assert_isolated(
        [dict(Mounts=[dict(Type="bind", Source=str(tmp_path / "runtime-config"))], Config=dict(Env=["PATH=/usr/bin"]))],
        [private],
    )
    for container in [
        dict(Mounts=[dict(Type="bind", Source=str(private / "canary"))]),
        dict(Mounts=[dict(Type="bind", Source=str(tmp_path))]),
        dict(Config=dict(Env=["CANARY=" + str(private)])),
        dict(Config=dict(Env=["XS_HELDOUT_SECRET=canary"])),
    ]:
        with pytest.raises(EvaluationError):
            assert_isolated([container], [private])


def test_fault_profiles_cover_all_disposable_workers(monkeypatch):
    from synthetic.evaluation import probes

    commands = []
    monkeypatch.setattr(probes, "workers", lambda _: ["one", "two", "three"])
    monkeypatch.setattr(probes.subprocess, "run", lambda cmd, **kwargs: commands.append(cmd))
    probes.set_fault(None, "exhausted")
    assert {cmd[2] for cmd in commands} == {"one", "two", "three"}
