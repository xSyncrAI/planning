"""Demo target proof, private state, reset decisions and onboarding, with no Docker or database."""

import ast
import json
import re
import stat
from pathlib import Path

import psycopg
import pytest
from localdev import demo, manage
from localdev.demo import (
    DATABASE,
    REPLACEMENT,
    AccountFailure,
    AccountRecord,
    Claim,
    DatabaseFact,
    Facts,
    Refusal,
)
from localdev.demo_inventory import OWNERS

TOKEN = "a" * 64
MARKER = demo.MARKER_PREFIX + TOKEN
CLAIMED = Claim(TOKEN, "42")
ALDER, BIRCH = OWNERS
REPOSITORY = Path(__file__).resolve().parents[2]


def facts(
    main=MARKER, next_comment="absent", identifier="42", allow=True, roles=("x",)
):
    databases = {
        "postgres": DatabaseFact(None, True),
        "xsyncrai": DatabaseFact(None, True),
    }
    if main != "absent":
        databases[DATABASE] = DatabaseFact(main, allow)
    if next_comment != "absent":
        databases[REPLACEMENT] = DatabaseFact(next_comment, True)
    return Facts(identifier, databases, frozenset(roles), True)


def fresh_facts(identifier="42", **extra):
    return facts(main="absent", identifier=identifier, roles=(), **extra)


def journal(phase, services=(), unrelated=0):
    return {
        "phase": phase,
        "services": list(services),
        "unrelated_accounts": unrelated,
    }


# ----- private state -------------------------------------------------------------------------
@pytest.fixture
def private(monkeypatch, tmp_path):
    folder = tmp_path / "private"
    folder.mkdir(mode=0o700)
    monkeypatch.setattr(manage, "PRIVATE", folder)
    monkeypatch.setattr(manage, "PROFILE", folder / ".env.database-compose.json")
    return folder


def bytes_and_modes(folder):
    return {
        p.name: (stat.S_IMODE(p.stat().st_mode), p.read_bytes())
        for p in folder.iterdir()
    }


def test_bootstrap_writes_private_files_and_a_claim_without_identifier(private):
    demo.bootstrap_private(private)
    claim = demo.read_claim(private)
    assert claim.cluster_identifier is None and demo.TOKEN_PATTERN.fullmatch(
        claim.token
    )
    target = demo.load_target(private)
    assert (target.host, target.port, target.database) == (
        "postgres",
        5432,
        "xsyncrai_demo",
    )
    modes = {p.name: stat.S_IMODE(p.stat().st_mode) for p in private.iterdir()}
    assert modes.pop("api-auth.json") == 0o644
    assert modes.pop("api-app.json") == 0o644
    assert modes.pop("runtime-workflow.json") == 0o644
    assert modes.pop("runtime-sync.json") == 0o644
    assert modes.pop("workflow-service-secret") == 0o644
    assert set(modes.values()) == {0o600}
    assert not (private / demo.PASSWORDS).exists()


def test_repeated_bootstrap_keeps_every_byte_and_mode(private):
    demo.bootstrap_private(private)
    before = bytes_and_modes(private)
    demo.bootstrap_private(private)
    assert before == bytes_and_modes(private)
    demo.record_cluster(private, demo.read_claim(private), "42")
    claimed = bytes_and_modes(private)
    demo.bootstrap_private(private)
    assert claimed == bytes_and_modes(private)


def test_interrupted_bootstrap_only_adds_what_is_missing(private):
    demo.bootstrap_private(private)
    claim = (private / demo.CLAIM).read_bytes()
    profile = (private / demo.PROFILE).read_bytes()
    (private / "postgres-password").unlink()
    (private / "api-auth.json").unlink()
    (private / "app.json").unlink()
    demo.bootstrap_private(private)
    assert (private / demo.CLAIM).read_bytes() == claim
    assert (private / demo.PROFILE).read_bytes() == profile
    assert (private / "app.json").exists() and (private / "api-auth.json").exists()


def test_claimed_folder_with_a_missing_file_refuses_instead_of_rewriting(private):
    demo.bootstrap_private(private)
    demo.record_cluster(private, demo.read_claim(private), "42")
    (private / "postgres-password").unlink()
    before = bytes_and_modes(private)
    with pytest.raises(Refusal, match="private folder incomplete"):
        demo.bootstrap_private(private)
    assert before == bytes_and_modes(private)


def test_folder_with_files_and_no_claim_refuses(private):
    (private / "other").write_text("x")
    with pytest.raises(Refusal, match="private claim"):
        demo.bootstrap_private(private)
    assert [p.name for p in private.iterdir()] == ["other"]


def test_lock_names_do_not_make_a_folder_nonempty(private):
    (private / ".demo-lock").symlink_to("host:1:start")
    demo.bootstrap_private(private)
    assert (private / demo.CLAIM).exists()


def test_ordinary_profile_refuses_before_any_connection(private, monkeypatch):
    def no_connection(*_, **__):
        raise AssertionError("connected")

    monkeypatch.setattr(psycopg, "connect", no_connection)
    (private / demo.ORDINARY_PROFILE).write_text("{}")
    with pytest.raises(Refusal, match="ordinary profile"):
        demo.bootstrap_private(private)
    with pytest.raises(Refusal):
        demo.preflight(private)
    assert demo.main("demo-reset-check", confirm=DATABASE) == 3


@pytest.mark.parametrize(
    "profile",
    [
        ("other", 5432, DATABASE),
        ("postgres", 5433, DATABASE),
        ("postgres", 5432, "xsyncrai"),
    ],
)
def test_reset_proves_the_target_identity_before_any_connection(
    private, monkeypatch, profile
):
    def no_connection(*_, **__):
        raise AssertionError("connected")

    monkeypatch.setattr(psycopg, "connect", no_connection)
    manage.Target.generate(*profile).save(private / demo.PROFILE)
    path = private / demo.CLAIM
    path.write_text(json.dumps({"token": TOKEN, "cluster_identifier": "42"}))
    path.chmod(0o600)
    with pytest.raises(Refusal, match="target identity"):
        demo.reset_step(private, "check")


def test_reset_refuses_an_ordinary_folder_by_name(private, capsys):
    (private / demo.ORDINARY_PROFILE).write_text("{}")
    assert demo.main("demo-reset-check", confirm=DATABASE) == 3
    assert "ordinary profile" in capsys.readouterr().err


def test_wrong_target_in_a_demo_profile_refuses(private):
    manage.Target.generate("other", 5432, DATABASE).save(private / demo.PROFILE)
    with pytest.raises(Refusal, match="target identity"):
        demo.load_target(private)


def test_ordinary_database_profile_refuses(private):
    manage.Target.generate("postgres", 5432, "xsyncrai").save(private / demo.PROFILE)
    with pytest.raises(Refusal, match="target identity"):
        demo.load_target(private)


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "[]",
        json.dumps({"token": TOKEN}),
        json.dumps({"token": "short", "cluster_identifier": None}),
        json.dumps({"token": TOKEN, "cluster_identifier": "not-digits"}),
        json.dumps({"token": TOKEN, "cluster_identifier": None, "force": True}),
    ],
)
def test_malformed_claim_refuses(private, content):
    path = private / demo.CLAIM
    path.write_text(content)
    path.chmod(0o600)
    with pytest.raises(Refusal, match="private claim"):
        demo.read_claim(private)


def test_absent_loose_or_linked_claim_refuses(private, tmp_path):
    with pytest.raises(Refusal, match="private claim"):
        demo.read_claim(private)
    path = private / demo.CLAIM
    path.write_text(json.dumps({"token": TOKEN, "cluster_identifier": None}))
    path.chmod(0o644)
    with pytest.raises(Refusal, match="private claim"):
        demo.read_claim(private)
    path.unlink()
    other = tmp_path / "other"
    other.write_text("{}")
    other.chmod(0o600)
    path.symlink_to(other)
    with pytest.raises(Refusal, match="private claim"):
        demo.read_claim(private)


@pytest.mark.parametrize(
    "content",
    [
        "{bad",
        json.dumps({"phase": "other", "services": []}),
        json.dumps({"phase": "replacing"}),
        json.dumps(
            {"phase": "replacing", "services": ["postgres"], "unrelated_accounts": 0}
        ),
        json.dumps({"phase": "replacing", "services": [], "unrelated_accounts": "1"}),
        json.dumps({"phase": "replacing", "services": []}),
    ],
)
def test_malformed_journal_refuses(private, content):
    path = private / demo.JOURNAL
    path.write_text(content)
    path.chmod(0o600)
    with pytest.raises(Refusal, match="reset journal"):
        demo.read_journal(private)


def test_journal_write_is_atomic_and_private(private):
    demo.write_journal(private, "quiescing", ["api"], 0)
    assert demo.read_journal(private) == journal("quiescing", ["api"])
    assert stat.S_IMODE((private / demo.JOURNAL).stat().st_mode) == 0o600
    assert not list(private.glob("*.tmp"))


def test_partial_password_file_refuses_and_a_second_generation_cannot_overwrite(
    private,
):
    passwords = demo.generate_passwords(private)
    assert set(passwords) == {owner.alias for owner in OWNERS}
    assert all(len(value) == 32 for value in passwords.values())
    assert stat.S_IMODE((private / demo.PASSWORDS).stat().st_mode) == 0o600
    before = (private / demo.PASSWORDS).read_bytes()
    with pytest.raises(FileExistsError):
        demo.generate_passwords(private)
    assert (private / demo.PASSWORDS).read_bytes() == before
    (private / demo.PASSWORDS).write_text(json.dumps({"alder": "x"}))
    with pytest.raises(Refusal, match="password file"):
        demo.read_passwords(private)


def test_ordinary_prepare_refuses_a_demo_folder_without_writing(private):
    demo.bootstrap_private(private)
    before = bytes_and_modes(private)
    with pytest.raises(ValueError, match="refuses a demo private folder"):
        manage.prepare()
    assert before == bytes_and_modes(private)


def test_ordinary_prepare_is_unchanged_without_a_claim(private):
    manage.prepare()
    assert sorted(p.name for p in private.iterdir()) == sorted(
        [
            ".env.database-compose.json",
            "postgres-password",
            "api-auth.json",
            "api-app.json",
            "runtime-workflow.json",
            "runtime-sync.json",
            "workflow-service-secret",
            *(f"{c}.json" for c in manage.CAPABILITIES),
        ]
    )


# ----- proof ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "claim, observed, check",
    [
        (Claim(TOKEN, None), facts(), "cluster identifier"),
        (Claim(TOKEN, "7"), facts(), "cluster identifier"),
        (CLAIMED, facts(main="absent"), "target database"),
        (CLAIMED, facts(main=None), "database marker"),
        (CLAIMED, facts(main=demo.MARKER_PREFIX + "b" * 64), "database marker"),
        (CLAIMED, facts(main="xsyncrai-disposable:" + "0" * 24), "database marker"),
        (CLAIMED, facts(allow=False), "reset fence without journal"),
    ],
)
def test_each_absent_or_mismatched_proof_refuses(claim, observed, check):
    with pytest.raises(Refusal) as refusal:
        demo.prove_main(claim, observed)
    assert str(refusal.value) == check
    assert TOKEN not in str(refusal.value) and "42" not in str(refusal.value)


def test_complete_proof_passes():
    demo.prove_main(CLAIMED, facts())


@pytest.mark.parametrize(
    "name", ["xsyncrai", "postgres", "template1", "other", "", DATABASE + "x"]
)
def test_any_other_name_is_rejected_before_a_statement_is_built(name):
    with pytest.raises(Refusal, match="database name"):
        demo.database_identifier(name)


def test_only_the_fixed_names_build_a_statement():
    assert demo.database_identifier(DATABASE) and demo.database_identifier(REPLACEMENT)


def test_setup_may_only_claim_a_pristine_cluster():
    claim = Claim(TOKEN, None)
    assert demo.classify_setup(claim, fresh_facts(), None, True) == "fresh"
    for planted in (
        facts(main="absent", roles=("xs_app",)),
        Facts(
            "42",
            {"postgres": DatabaseFact(None, True), "other": DatabaseFact(None, True)},
            frozenset(),
            True,
        ),
        Facts("42", {"postgres": DatabaseFact(None, True)}, frozenset(), False),
    ):
        with pytest.raises(Refusal, match="not pristine"):
            demo.classify_setup(claim, planted, None, True)


def test_setup_may_reclaim_a_replaced_pristine_volume():
    assert (
        demo.classify_setup(CLAIMED, fresh_facts(identifier="99"), None, True)
        == "fresh"
    )


def test_setup_never_adopts_an_existing_database():
    with pytest.raises(Refusal, match="cluster identifier"):
        demo.classify_setup(Claim(TOKEN, None), facts(), None, True)
    with pytest.raises(Refusal, match="database marker"):
        demo.classify_setup(CLAIMED, facts(main=None), None, True)


def test_first_creation_recovers_only_with_a_matching_identifier():
    empty = fresh_facts(next_comment=None)
    assert demo.classify_setup(CLAIMED, empty, None, True) == "fresh"
    with pytest.raises(Refusal, match="not pristine"):
        demo.classify_setup(CLAIMED, empty, None, False)
    with pytest.raises(Refusal, match="not pristine"):
        demo.classify_setup(Claim(TOKEN, None), empty, None, True)
    marked = fresh_facts(next_comment=MARKER)
    assert demo.classify_setup(CLAIMED, marked, None, True) == "interrupted"
    with pytest.raises(Refusal, match="not pristine"):
        demo.classify_setup(Claim(TOKEN, "7"), marked, None, True)


def test_setup_refuses_while_a_journal_exists():
    with pytest.raises(Refusal, match="reset incomplete"):
        demo.classify_setup(CLAIMED, facts(), journal("quiescing"), True)


def test_cli_offers_no_force_or_target_option():
    source = (REPOSITORY / "localdev/manage.py").read_text()
    for word in ("--force", "--host", "--database", "--url", "--fault"):
        assert word not in source


# ----- reset state table ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "observed, recorded, empty, action",
    [
        (facts(), None, True, "start"),
        (facts(next_comment=MARKER), None, True, "start"),
        (facts(next_comment=None), None, True, "start"),
        (facts(), journal("quiescing"), True, "quiesce"),
        (facts(allow=False), journal("quiescing"), True, "quiesce"),
        (facts(allow=False), journal("replacing"), True, "redo"),
        (facts(allow=False, next_comment=MARKER), journal("replacing"), True, "redo"),
        (facts(), journal("replacing"), True, "redo"),
        (
            facts(main="absent", next_comment=MARKER),
            journal("replacing"),
            True,
            "rename",
        ),
        (facts(), journal("replaced"), True, "postcheck"),
    ],
)
def test_reset_state_table_actions(observed, recorded, empty, action):
    assert demo.reset_action(CLAIMED, observed, recorded, empty) == action


@pytest.mark.parametrize(
    "claim, observed, recorded, empty, check",
    [
        (Claim(TOKEN, None), facts(), None, True, "cluster identifier"),
        (Claim(TOKEN, "7"), facts(), None, True, "cluster identifier"),
        (CLAIMED, facts(allow=False), None, True, "reset fence without journal"),
        (CLAIMED, facts(main=None), None, True, "database marker"),
        (CLAIMED, facts(main=None), journal("quiescing"), True, "database marker"),
        (CLAIMED, facts(main=None), journal("replacing"), True, "database marker"),
        (CLAIMED, facts(main=None), journal("replaced"), True, "database marker"),
        (
            CLAIMED,
            facts(main="xsyncrai-demo:" + "b" * 64),
            None,
            True,
            "database marker",
        ),
        (CLAIMED, facts(main="absent"), None, True, "target database"),
        (
            CLAIMED,
            facts(main="absent", next_comment=MARKER),
            None,
            True,
            "target database",
        ),
        (
            CLAIMED,
            facts(main="absent", next_comment=MARKER),
            journal("quiescing"),
            True,
            "target database",
        ),
        (
            CLAIMED,
            facts(main="absent", next_comment=None),
            journal("replacing"),
            True,
            "target database",
        ),
        (
            CLAIMED,
            facts(main="absent", next_comment="xsyncrai-demo:" + "b" * 64),
            journal("replacing"),
            True,
            "target database",
        ),
        (CLAIMED, facts(main="absent"), journal("replacing"), True, "target database"),
        (CLAIMED, facts(main="absent"), journal("replaced"), True, "target database"),
        (CLAIMED, facts(next_comment=None), None, False, "replacement database"),
        (
            CLAIMED,
            facts(next_comment="xsyncrai-demo:" + "b" * 64),
            None,
            True,
            "replacement database",
        ),
        (
            CLAIMED,
            facts(next_comment=None, allow=False),
            journal("replacing"),
            False,
            "replacement database",
        ),
    ],
)
def test_reset_state_table_refusals(claim, observed, recorded, empty, check):
    with pytest.raises(Refusal) as refusal:
        demo.reset_action(claim, observed, recorded, empty)
    assert str(refusal.value) == check


class FakeCluster:
    def __init__(self):
        self.statements = []

    def execute(self, statement, parameters=None):
        self.statements.append(
            statement.as_string() if hasattr(statement, "as_string") else statement
        )

        class Result:
            @staticmethod
            def fetchone():
                return (0,)

        return Result()


def test_create_replacement_refuses_a_foreign_leftover_without_a_statement():
    cluster = FakeCluster()
    with pytest.raises(Refusal, match="replacement database"):
        demo.create_replacement(cluster, CLAIMED, facts(next_comment="other"), True)
    with pytest.raises(Refusal, match="replacement database"):
        demo.create_replacement(cluster, CLAIMED, facts(next_comment=None), False)
    assert cluster.statements == []


def test_create_replacement_revokes_public_connect_and_marks():
    cluster = FakeCluster()
    demo.create_replacement(cluster, CLAIMED, facts(), True)
    text = " | ".join(cluster.statements)
    assert "CREATE DATABASE" in text and "COMMENT ON DATABASE" in text
    assert "REVOKE CONNECT" in text and "PUBLIC" in text


def test_create_replacement_fault_stops_at_each_point():
    seen = []
    demo.create_replacement(FakeCluster(), CLAIMED, facts(), True, seen.append)
    assert seen == ["before-create", "after-create", "after-marker", "after-revoke"]


def test_rename_refuses_while_main_exists_or_without_marker():
    cluster = FakeCluster()
    with pytest.raises(Refusal):
        demo.rename_replacement(cluster, CLAIMED, facts(next_comment=MARKER))
    with pytest.raises(Refusal):
        demo.rename_replacement(
            cluster, CLAIMED, facts(main="absent", next_comment=None)
        )
    assert cluster.statements == []
    demo.rename_replacement(cluster, CLAIMED, facts(main="absent", next_comment=MARKER))
    assert (
        "REVOKE CONNECT" in cluster.statements[0] and "RENAME" in cluster.statements[1]
    )


def test_fence_refuses_a_prepared_transaction():
    cluster = FakeCluster()
    prepared = iter([(1,)])

    def execute(statement, parameters=None):
        cluster.statements.append(statement)

        class Result:
            @staticmethod
            def fetchone():
                return next(prepared)

        return Result()

    cluster.execute = execute
    with pytest.raises(Refusal, match="prepared transaction"):
        demo.fence(cluster)


def test_guarded_initialize_grants_runtime_logins_last(monkeypatch, private):
    calls = []
    target = manage.Target.generate("postgres", 5432, DATABASE)
    monkeypatch.setattr(manage, "admin_url", lambda t: "url")
    monkeypatch.setattr(
        demo,
        "bootstrap",
        lambda t, url: calls.append(("bootstrap", set(t.credentials))),
    )
    monkeypatch.setattr(
        demo,
        "migrate",
        lambda t, history, revision, initialize: calls.append(
            ("migrate", set(t.credentials), history)
        ),
    )

    class Authority:
        def __init__(self, t, url):
            assert set(t.credentials) == set(demo.MIGRATORS)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(demo, "initialization_authority", Authority)
    demo.guarded_initialize(target)
    migrators = set(demo.MIGRATORS)
    assert calls[0] == ("bootstrap", migrators)
    assert [c[2] for c in calls if c[0] == "migrate"] == [
        "app",
        "workflow",
        "evaluation",
    ]
    assert all(c[1] == migrators for c in calls if c[0] == "migrate")
    assert calls[-1] == ("bootstrap", set(target.credentials))
    assert len([c for c in calls if c[0] == "bootstrap"]) == 2


def test_guarded_initialize_failure_never_reaches_the_runtime_grant(
    monkeypatch, private
):
    calls = []
    target = manage.Target.generate("postgres", 5432, DATABASE)
    monkeypatch.setattr(manage, "admin_url", lambda t: "url")
    monkeypatch.setattr(
        demo, "bootstrap", lambda t, url: calls.append(set(t.credentials))
    )

    def failing(*_, **__):
        raise RuntimeError("migration failed")

    monkeypatch.setattr(demo, "migrate", failing)

    class Authority:
        def __init__(self, t, url):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(demo, "initialization_authority", Authority)
    with pytest.raises(RuntimeError):
        demo.guarded_initialize(target)
    assert calls == [set(demo.MIGRATORS)]


# ----- reset journal ordering -------------------------------------------------------------------
@pytest.fixture
def reset_private(private, monkeypatch):
    demo.bootstrap_private(private)
    claim = demo.record_cluster(private, demo.read_claim(private), "42")

    def observed(fact):
        monkeypatch.setattr(demo, "_observed", lambda _: (fact, True))

    observed(
        Facts(
            "42",
            {DATABASE: DatabaseFact(claim.marker, True)},
            frozenset(("x",)),
            True,
        )
    )
    return private, claim, observed


def test_finish_refuses_while_the_fence_is_up(reset_private):
    private, claim, observed = reset_private
    demo.write_journal(private, "quiescing", ["api"], 0)
    observed(
        Facts("42", {DATABASE: DatabaseFact(claim.marker, False)}, frozenset(), True)
    )
    with pytest.raises(Refusal, match="reset fence"):
        demo.reset_finish(private)
    assert (private / demo.JOURNAL).exists()


def test_finish_refuses_before_the_post_check_phase(reset_private):
    private, claim, observed = reset_private
    demo.write_journal(private, "replacing", ["api"], 0)
    with pytest.raises(Refusal, match="reset order"):
        demo.reset_finish(private)
    assert (private / demo.JOURNAL).exists()


def test_begin_records_no_count_while_writers_still_run(reset_private, monkeypatch):
    private, *_ = reset_private

    def no_connection(*_, **__):
        raise AssertionError("counted before the fence")

    monkeypatch.setattr(psycopg, "connect", no_connection)
    demo.reset_step(private, "begin", services=["api"])
    assert demo.read_journal(private) == journal("quiescing", ["api"], None)


class FenceLog:
    """A cluster and a held connection that record their order in one list."""

    def __init__(self, count=2, prepared=0, schema=True):
        self.log, self.count, self.prepared, self.schema = [], count, prepared, schema
        self.sessions = 1

    def _result(self, value):
        class Result:
            @staticmethod
            def fetchone():
                return (value,)

        return Result()

    def execute(self, statement, parameters=None):
        text = statement.as_string() if hasattr(statement, "as_string") else statement
        if "pg_prepared_xacts" in text:
            self.log.append("prepared")
            return self._result(self.prepared)
        if "pg_terminate_backend" in text:
            self.log.append(f"terminate keep={parameters[1]}")
            return self._result(1)
        if "pg_stat_activity" in text:
            return self._result(0)
        self.log.append(text)
        return self._result(0)

    def connect(self, database):
        assert database == DATABASE
        self.log.append("hold")
        log = self

        class Held:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                log.log.append("release")
                return False

            def execute(self, statement, parameters=None):
                if "pg_backend_pid" in statement:
                    return log._result(77)
                if "to_regclass" in statement:
                    return log._result("app.users" if log.schema else None)
                log.log.append("count")
                return log._result(log.count)

        return Held()


def test_count_runs_only_after_new_connections_are_denied_and_sessions_end():
    log = FenceLog()
    assert demo.fence_and_count(log, log) == 2
    order = log.log
    limit = next(i for i, s in enumerate(order) if "CONNECTION LIMIT 0" in s)
    hold = order.index("hold")
    denied = next(i for i, s in enumerate(order) if "ALLOW_CONNECTIONS false" in s)
    ended = order.index("terminate keep=77")
    assert limit < hold < denied < ended < order.index("count") < order.index("release")
    assert order[-1] == "terminate keep=None"


def test_connections_reopen_only_under_the_superuser_only_limit():
    log = FenceLog()
    demo.fence_and_count(log, log)
    reopen = next(i for i, s in enumerate(log.log) if "ALLOW_CONNECTIONS true" in s)
    limit = next(i for i, s in enumerate(log.log) if "CONNECTION LIMIT 0" in s)
    assert limit < reopen


def test_prepared_transaction_refuses_before_any_count():
    log = FenceLog(prepared=1)
    with pytest.raises(Refusal, match="prepared transaction"):
        demo.fence_and_count(log, log)
    assert "count" not in log.log and "release" in log.log


def test_database_without_a_schema_counts_zero():
    log = FenceLog(schema=False)
    assert demo.fence_and_count(log, log) == 0
    assert "count" not in log.log


def test_lift_restores_the_limit_before_connections():
    log = FenceLog()
    demo.lift_fence(log)
    assert (
        "CONNECTION LIMIT -1" in log.log[0] and "ALLOW_CONNECTIONS true" in log.log[1]
    )


@pytest.mark.parametrize("point", ["after-limit", "after-hold", "after-fence"])
def test_fence_faults_stop_at_each_point(point):
    class Stop(Exception):
        pass

    def fault(reached):
        if reached == point:
            raise Stop

    log = FenceLog()
    with pytest.raises(Stop):
        demo.fence_and_count(log, log, fault)
    assert "count" not in log.log


def test_limit_without_a_journal_counts_as_a_leftover_fence():
    observed = Facts(
        "42",
        {DATABASE: DatabaseFact(MARKER, True, 0)},
        frozenset(("x",)),
        True,
    )
    with pytest.raises(Refusal, match="reset fence without journal"):
        demo.prove_main(CLAIMED, observed)
    with pytest.raises(Refusal, match="reset fence without journal"):
        demo.reset_action(CLAIMED, observed, None, True)
    assert demo.reset_action(CLAIMED, observed, journal("quiescing"), True) == "quiesce"


def _fence_step(private, claim, observed, monkeypatch, count):
    class NoLock:
        def __init__(self, _):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(demo, "Cluster", NoLock)
    monkeypatch.setattr(demo, "fence_and_count", lambda *_: count)
    calls = []
    monkeypatch.setattr(demo, "fence", lambda _: calls.append("fence"))
    return calls


def test_fence_step_replaces_a_stale_count_after_an_interrupted_release(
    reset_private, monkeypatch
):
    """Services ran again after the first count, so the rerun must measure again."""
    private, claim, observed = reset_private
    demo.write_journal(private, "quiescing", ["api"], 0)
    _fence_step(private, claim, observed, monkeypatch, 4)
    demo.reset_step(private, "fence")
    assert demo.read_journal(private) == journal("quiescing", ["api"], 4)


def test_fence_step_keeps_the_count_once_the_original_may_be_gone(
    reset_private, monkeypatch
):
    """An empty replacement after a crash must not overwrite the real count."""
    private, claim, observed = reset_private
    demo.write_journal(private, "replacing", ["api"], 4)
    calls = _fence_step(private, claim, observed, monkeypatch, 0)
    demo.reset_step(private, "fence")
    assert calls == ["fence"]
    assert demo.read_journal(private) == journal("replacing", ["api"], 4)


def test_replacement_cannot_start_without_a_measured_count(reset_private, monkeypatch):
    private, claim, observed = reset_private
    demo.write_journal(private, "quiescing", ["api"], None)
    observed(
        Facts("42", {DATABASE: DatabaseFact(claim.marker, False)}, frozenset(), True)
    )
    _fence_step(private, claim, observed, monkeypatch, 0)
    with pytest.raises(Refusal, match="reset journal"):
        demo.reset_step(private, "mark-replacing")
    assert demo.read_journal(private)["phase"] == "quiescing"


def test_finish_refuses_while_the_limit_remains(reset_private):
    private, claim, observed = reset_private
    demo.write_journal(private, "quiescing", [], 0)
    observed(
        Facts("42", {DATABASE: DatabaseFact(claim.marker, True, 0)}, frozenset(), True)
    )
    with pytest.raises(Refusal, match="reset fence"):
        demo.reset_finish(private)
    assert (private / demo.JOURNAL).exists()


def test_finish_reports_removed_accounts_only_after_a_replacement(
    reset_private, capsys
):
    private, *_ = reset_private
    demo.write_journal(private, "quiescing", [], 3)
    demo.reset_finish(private)
    assert "Removed" not in capsys.readouterr().out
    demo.write_journal(private, "replaced", [], 3)
    demo.reset_finish(private)
    assert "Removed 3 accounts outside the demo inventory." in capsys.readouterr().out


def test_later_journal_phases_keep_the_count(reset_private, monkeypatch):
    private, claim, observed = reset_private
    demo.write_journal(private, "quiescing", ["api"], 3)
    observed(
        Facts("42", {DATABASE: DatabaseFact(claim.marker, False)}, frozenset(), True)
    )

    class NoLock:
        def __init__(self, _):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(demo, "Cluster", NoLock)
    demo.reset_step(private, "mark-replacing")
    assert demo.read_journal(private) == journal("replacing", ["api"], 3)
    demo.reset_step(private, "mark-replaced")
    assert demo.read_journal(private) == journal("replaced", ["api"], 3)


def test_finish_without_a_journal_refuses(reset_private):
    private, *_ = reset_private
    with pytest.raises(Refusal, match="reset journal"):
        demo.reset_finish(private)


def test_begin_never_overwrites_an_existing_journal(reset_private):
    private, *_ = reset_private
    demo.write_journal(private, "quiescing", ["api", "workflow"], 0)
    demo.reset_step(private, "begin", services=["frontend"])
    assert demo.read_journal(private)["services"] == ["api", "workflow"]


@pytest.mark.parametrize(
    "step",
    ["fence", "lift", "mark-replacing", "create", "drop", "rename", "mark-replaced"],
)
def test_no_destructive_step_runs_without_a_journal(reset_private, step, monkeypatch):
    private, *_ = reset_private

    def no_connection(*_, **__):
        raise AssertionError("connected")

    monkeypatch.setattr(psycopg, "connect", no_connection)
    with pytest.raises(Refusal, match="reset journal"):
        demo.reset_step(private, step)


@pytest.mark.parametrize(
    "operation",
    [
        "demo-reset-check",
        "demo-reset-begin",
        "demo-reset-fence",
        "demo-reset-create",
        "demo-reset-drop",
        "demo-reset-rename",
        "demo-reset-initialize",
        "demo-reset-finish",
    ],
)
@pytest.mark.parametrize("confirm", [None, "xsyncrai", "yes"])
def test_each_reset_operation_requires_the_exact_confirmation(
    private, operation, confirm, capsys
):
    assert demo.main(operation, confirm=confirm) == 3
    assert "reset confirmation" in capsys.readouterr().err


# ----- accounts -----------------------------------------------------------------------------------
def record(owner=ALDER, **changes):
    values = dict(
        email_display=owner.email,
        display_name=owner.name,
        verified=True,
        disabled=False,
        credential_version=1,
        memberships=(("org-" + owner.alias, owner.organization, "owner", False),),
        credentials=(("password", 1, True),),
    )
    values.update(changes)
    return AccountRecord(**values)


@pytest.mark.parametrize(
    "changes, difference",
    [
        ({"disabled": True}, "disabled user"),
        ({"email_display": "other@x.test"}, "changed address"),
        ({"display_name": "Other"}, "changed name"),
        ({"memberships": ()}, "membership count"),
        (
            {
                "memberships": (
                    ("a", "Alder Demo Supply", "owner", False),
                    ("b", "B", "owner", False),
                )
            },
            "membership count",
        ),
        ({"memberships": (("a", "Other", "owner", False),)}, "other organization"),
        (
            {"memberships": (("a", "Alder Demo Supply", "viewer", False),)},
            "non-owner membership",
        ),
        (
            {"memberships": (("a", "Alder Demo Supply", "owner", True),)},
            "revoked membership",
        ),
        ({"credential_version": 2}, "user credential version"),
        ({"credentials": (("password", 2, True),)}, "changed credential"),
        ({"credentials": (("password", 1, False),)}, "changed credential"),
        ({"credentials": ()}, "changed credential"),
    ],
)
def test_each_account_modification_is_named(changes, difference):
    assert difference in demo.account_differences(ALDER, record(**changes))


def test_consistent_account_has_no_difference():
    assert demo.account_differences(ALDER, record()) == []


PASSWORDS = {
    "alder": "alder synthetic password 81",
    "birch": "birch synthetic password 81",
}


@pytest.fixture
def hashes():
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    hasher = PasswordHash(
        (Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4),)
    )
    return {alias: hasher.hash(value) for alias, value in PASSWORDS.items()} | {
        "other": hasher.hash("a different synthetic password 81")
    }


def lookup_from(table):
    return lambda email: table.get(email)


def test_matching_credentials_pass(hashes):
    states = demo.evaluate_accounts(
        {"alder": record(), "birch": record(BIRCH, verified=False)},
        PASSWORDS,
        lookup_from({ALDER.email: hashes["alder"], BIRCH.email: hashes["birch"]}),
    )
    assert states == {"alder": "verified", "birch": "unverified"}


def test_absent_owner_needs_no_password(hashes):
    states = demo.evaluate_accounts({}, None, lookup_from({}))
    assert states == {"alder": "absent", "birch": "absent"}


def test_same_algorithm_same_version_replacement_refuses_without_values(hashes):
    with pytest.raises(Refusal) as refusal:
        demo.evaluate_accounts(
            {"alder": record(), "birch": record(BIRCH)},
            PASSWORDS,
            lookup_from({ALDER.email: hashes["other"], BIRCH.email: hashes["birch"]}),
        )
    text = str(refusal.value)
    assert "alder: credential mismatch" in text
    assert hashes["other"] not in text and PASSWORDS["alder"] not in text


def test_no_lookup_row_counts_as_a_mismatch(hashes):
    with pytest.raises(Refusal, match="credential mismatch"):
        demo.evaluate_accounts(
            {"alder": record()},
            PASSWORDS,
            lookup_from({}),
        )


def test_lost_password_file_refuses_without_a_lookup(hashes):
    def no_lookup(_):
        raise AssertionError("looked up")

    with pytest.raises(Refusal, match="password file missing"):
        demo.evaluate_accounts({"alder": record()}, None, no_lookup)


def test_shared_organization_refuses(hashes):
    shared = (("same", ALDER.organization, "owner", False),)
    other = (("same", BIRCH.organization, "owner", False),)
    with pytest.raises(Refusal, match="shared organization"):
        demo.evaluate_accounts(
            {
                "alder": record(memberships=shared),
                "birch": record(BIRCH, memberships=other),
            },
            PASSWORDS,
            lookup_from({ALDER.email: hashes["alder"], BIRCH.email: hashes["birch"]}),
        )


def test_verify_never_raises_on_a_malformed_hash():
    assert demo.password_verifies("x", "not a hash") is False


def test_argon2_configuration_matches_the_backend():
    source = (REPOSITORY / "backend/src/passwords.py").read_text()
    assert "Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4)" in source
    assert "Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4)" in " ".join(
        (REPOSITORY / "localdev/demo.py").read_text().split()
    ).replace("( ", "(").replace(", )", ")").replace(" )", ")")


# ----- preflight reads only ---------------------------------------------------------------------
class FakeInspector:
    def __init__(self, observed, records=None, empty=True, schema=True, table=None):
        self.observed, self._records, self.empty = observed, records or {}, empty
        self.schema, self.table = schema, table or {}

    def facts(self):
        return self.observed

    def replacement_empty(self, _):
        return self.empty

    def has_schema(self):
        return self.schema

    def records(self):
        return self._records

    def credential_lookup(self, _):
        return lambda email: self.table.get(email)


def test_preflight_is_given_no_mutation_and_connects_to_nothing(private, monkeypatch):
    def no_connection(*_, **__):
        raise AssertionError("connected")

    monkeypatch.setattr(psycopg, "connect", no_connection)
    demo.bootstrap_private(private)
    before = bytes_and_modes(private)
    assert demo.preflight(private, FakeInspector(fresh_facts())) == (
        "fresh",
        {"alder": "absent", "birch": "absent"},
    )
    assert before == bytes_and_modes(private)


@pytest.mark.parametrize(
    "name",
    [
        "bootstrap",
        "migrate",
        "guarded_initialize",
        "generate_passwords",
        "record_cluster",
        "create_replacement",
        "rename_replacement",
        "fence",
        "drop_main",
        "lift_fence",
        "write_journal",
        "bootstrap_private",
    ],
)
def test_recording_fake_detects_no_mutating_call_during_preflight(
    private, monkeypatch, name
):
    demo.bootstrap_private(private)
    calls = []
    monkeypatch.setattr(demo, name, lambda *a, **k: calls.append(name))
    demo.preflight(private, FakeInspector(fresh_facts()))
    assert calls == []


def test_preflight_source_calls_no_mutation():
    tree = ast.parse((REPOSITORY / "localdev/demo.py").read_text())
    function = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "preflight"
    )
    called = {
        n.func.id
        for n in ast.walk(function)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    assert called <= {
        "Inspector",
        "read_claim",
        "load_target",
        "read_journal",
        "read_passwords",
        "classify_setup",
        "Refusal",
        "evaluate_accounts",
    }


def test_inspector_sets_read_only_on_every_connection(monkeypatch, private):
    statements = []

    class Connection:
        def execute(self, statement, parameters=None):
            statements.append(statement)

    monkeypatch.setattr(psycopg, "connect", lambda **_: Connection())
    (private / "postgres-password").write_text("x")
    demo.Inspector(private).connect("postgres")
    assert statements == ["SET default_transaction_read_only=on"]


def test_failed_inspection_refuses(private):
    demo.bootstrap_private(private)

    class Failing(FakeInspector):
        def facts(self):
            raise psycopg.OperationalError("connection details")

    with pytest.raises(Refusal) as refusal:
        demo.preflight(private, Failing(fresh_facts()))
    assert str(refusal.value) == "target inspection"


def test_failed_account_inspection_refuses(private):
    demo.bootstrap_private(private)
    claim = demo.record_cluster(private, demo.read_claim(private), "42")

    class Failing(FakeInspector):
        def records(self):
            raise psycopg.OperationalError("connection details")

    observed = Facts(
        "42", {DATABASE: DatabaseFact(claim.marker, True)}, frozenset(), True
    )
    with pytest.raises(Refusal, match="account inspection"):
        demo.preflight(private, Failing(observed))


def test_modified_account_refuses_in_preflight(private):
    demo.bootstrap_private(private)
    claim = demo.record_cluster(private, demo.read_claim(private), "42")
    observed = Facts(
        "42", {DATABASE: DatabaseFact(claim.marker, True)}, frozenset(), True
    )
    inspector = FakeInspector(observed, {"alder": record(disabled=True)})
    with pytest.raises(Refusal, match="disabled user"):
        demo.preflight(private, inspector)


# ----- onboarding ---------------------------------------------------------------------------------
class FakeHttp:
    """The public routes and inbox, recorded."""

    def __init__(self, register=202, request=202, confirm=200, deliver=True, inbox=200):
        self.statuses = dict(
            register=register, request=request, confirm=confirm, inbox=inbox
        )
        self.deliver = deliver
        self.calls = []
        self.messages = []

    def request(self, method, url, headers=None, body=None):
        path = url.split("//", 1)[1].split("/", 1)[1]
        self.calls.append((method, path, headers or {}, body))
        if path.endswith("auth/csrf"):
            return (
                200,
                {"set-cookie": "xs_prelogin_local=c; Path=/"},
                json.dumps({"csrf_token": "p" * 43}).encode(),
            )
        if path.endswith("auth/register"):
            return self.statuses["register"], {}, b"{}"
        if path.endswith("verification/request"):
            if self.deliver:
                email = json.loads(body)["email"]
                self.messages.append(
                    {"ID": f"m{len(self.messages)}", "To": [{"Address": email}]}
                )
            return self.statuses["request"], {}, b"{}"
        if path.endswith("verification/confirm"):
            return self.statuses["confirm"], {}, b"{}"
        if "api/v1/messages" in path:
            return (
                self.statuses["inbox"],
                {},
                json.dumps({"messages": self.messages}).encode(),
            )
        if "api/v1/message/" in path:
            return (
                200,
                {},
                json.dumps(
                    {"Text": "http://x/verify-email#token=" + "t" * 43}
                ).encode(),
            )
        raise AssertionError(path)

    def paths(self):
        return [path for _, path, _, _ in self.calls]


def onboarding(http):
    return demo.Onboarding(http, "http://127.0.0.1:5183", sleep=lambda _: None, wait=1)


def test_absent_owner_uses_the_public_routes_with_csrf_and_origin():
    http = FakeHttp()
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "absent", "birch": "verified"}
    )
    assert failures == {}
    assert "api/v1/auth/register" in http.paths()
    assert "api/v1/auth/verification/confirm" in http.paths()
    _, _, headers, body = next(c for c in http.calls if c[1].endswith("register"))
    assert (
        headers["Origin"] == "http://127.0.0.1:5183"
        and headers["X-CSRF-Token"] == "p" * 43
    )
    assert headers["Cookie"] == "xs_prelogin_local=c"
    assert json.loads(body) == {
        "name": ALDER.name,
        "organization_name": ALDER.organization,
        "email": ALDER.email,
        "password": PASSWORDS["alder"],
    }


def test_verified_owner_makes_no_call():
    http = FakeHttp()
    demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "verified", "birch": "verified"}
    )
    assert http.calls == []


def test_unverified_owner_only_verifies():
    http = FakeHttp()
    demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "unverified", "birch": "verified"}
    )
    assert "api/v1/auth/register" not in http.paths()
    assert "api/v1/auth/verification/confirm" in http.paths()


def test_suppressed_resend_reports_the_wait_and_never_confirms():
    http = FakeHttp(deliver=False)
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "unverified", "birch": "verified"}
    )
    assert "retry after about 60 seconds" in failures["alder"]
    assert "api/v1/auth/verification/confirm" not in http.paths()


def test_stale_message_is_never_used():
    http = FakeHttp(deliver=False)
    http.messages.append({"ID": "stale", "To": [{"Address": ALDER.email}]})
    with pytest.raises(AccountFailure, match="no new verification"):
        onboarding(http).verify(ALDER)
    assert not any("message/stale" in path for path in http.paths())


def test_invalid_token_is_a_failure_without_its_value():
    http = FakeHttp(confirm=400)
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "unverified", "birch": "verified"}
    )
    assert failures["alder"] == "verification token rejected"


def test_policy_rejection_is_named_without_the_password():
    http = FakeHttp(register=422)
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "absent", "birch": "verified"}
    )
    assert failures["alder"] == "registration rejected by policy"
    assert PASSWORDS["alder"] not in failures["alder"]


def test_inbox_unavailable_is_a_failure():
    http = FakeHttp(inbox=503)
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "unverified", "birch": "verified"}
    )
    assert failures["alder"] == "local inbox unavailable"


def test_one_failed_owner_does_not_stop_the_other():
    http = FakeHttp(register=503)
    failures = demo.advance_owners(
        onboarding(http), PASSWORDS, {"alder": "absent", "birch": "unverified"}
    )
    assert set(failures) == {"alder"}
    assert "api/v1/auth/verification/confirm" in http.paths()


def test_other_recipients_messages_are_ignored():
    http = FakeHttp(deliver=False)
    http.messages.append({"ID": "other", "To": [{"Address": "someone@else.test"}]})
    assert onboarding(http)._messages(ALDER) == []


# ----- inventory and static boundaries ----------------------------------------------------------
def test_inventory_is_two_distinct_test_owners():
    assert len({o.email for o in OWNERS}) == len({o.organization for o in OWNERS}) == 2
    assert all(o.email.endswith(".test") and o.email == o.email.lower() for o in OWNERS)


def test_inventory_passes_the_api_validator_and_password_policy():
    pytest.importorskip("email_validator")
    import sys

    sys.path.insert(0, str(REPOSITORY / "backend"))
    from src.apis.accounts import Registration
    from src.passwords import PasswordService

    for owner in OWNERS:
        Registration(
            name=owner.name,
            organization_name=owner.organization,
            email=owner.email,
            password="x" * 20,
        )
    assert (
        PasswordService()
        .hash(demo.secrets.token_urlsafe(24)[:32])
        .startswith("$argon2id$")
    )


def demo_sources():
    return [
        REPOSITORY / "localdev/demo.py",
        REPOSITORY / "localdev/demo_inventory.py",
    ]


@pytest.mark.parametrize(
    "word",
    [
        "verify_and_update",
        "UPDATE app.",
        "INSERT INTO app",
        "DELETE FROM app",
        "verified_at=",
        "register_owner",
        "request_verification",
        "confirm_verification",
        "GRANT ",
        "CREATE ROLE",
        "CREATE FUNCTION",
    ],
)
def test_demo_sources_bypass_no_onboarding_and_add_no_grant(word):
    for path in demo_sources():
        assert word not in path.read_text(), (path, word)


@pytest.mark.parametrize(
    "word",
    [
        "synthetic",
        "heldout",
        "held-out",
        "_".join(("XSYNCRAI", "HELDOUT")),
        ".xsyncrai",
        "seed",
        "DB1",
        "DB2",
        "DC0",
    ],
    ids=lambda word: f"term-{len(word)}",
)
def test_localdev_demo_names_no_fixture_or_held_out_material(word):
    for path in demo_sources():
        assert word not in path.read_text(), (path, word)


def _destructive_literals():
    tree = ast.parse((REPOSITORY / "localdev/demo.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "SQL":
            yield node


def test_destructive_statements_take_names_only_from_the_guard():
    tree = ast.parse((REPOSITORY / "localdev/demo.py").read_text())
    literals = [
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]
    destructive = [
        v
        for v in literals
        if v.lstrip()
        .upper()
        .startswith(
            ("DROP ", "ALTER DATABASE", "CREATE DATABASE", "REVOKE ", "COMMENT ON")
        )
    ]
    assert destructive
    assert all("{}" in value and "xsyncrai" not in value for value in destructive)
    source = (REPOSITORY / "localdev/demo.py").read_text()
    assert source.count("sql.Identifier(") == 1


def test_fault_argument_cannot_be_reached_from_the_command_line_or_environment():
    source = (REPOSITORY / "localdev/demo.py").read_text()
    tree = ast.parse(source)
    run = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run"
    )
    keywords = {
        keyword.arg
        for node in ast.walk(run)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
    }
    assert "fault" not in keywords
    assert "fault" not in {a.arg for a in run.args.kwonlyargs}
    assert "environ" not in source and "argv" not in source
    assert not re.search(r"\bfault\b", (REPOSITORY / "localdev/manage.py").read_text())
