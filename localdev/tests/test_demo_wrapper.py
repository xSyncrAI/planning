"""scripts/demo.sh with a stub docker. The real project is never used, and nothing is removed."""

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/demo.sh"
PROJECT = "xsyncrai-demo"
STUB = r"""#!/bin/sh
# Records every call. Answers come from files that a test can change.
printf '%s\n' "$*" >> "$STUB_DIR/calls"
args=" $* "
fail_if() { if grep -qxF "$1" "$STUB_DIR/fail" 2>/dev/null; then exit 1; fi; }
case "$args" in
  *" info "*) fail_if info; exit 0 ;;
  *" compose version "*) fail_if version; exit 0 ;;
esac
case "$args" in
  *" volume inspect "*) fail_if volume; printf '%s\n' "${STUB_VOLUME_OWNER:-xsyncrai-demo}"; exit 0 ;;
esac
case "$1" in
  ps)
    case "$args" in
      *"volume="*) fail_if holders; cat "$STUB_DIR/holders" 2>/dev/null; exit 0 ;;
      *) fail_if ps
         count=$(cat "$STUB_DIR/ps-count" 2>/dev/null || echo 0)
         printf '%s' "$((count + 1))" > "$STUB_DIR/ps-count"
         if [ -f "$STUB_DIR/ps-$count" ]; then cat "$STUB_DIR/ps-$count"; else cat "$STUB_DIR/ps"; fi
         exit 0 ;;
    esac ;;
esac
case "$args" in
  *" localdev.evidence prepare "*)
    [ -f "$STUB_DIR/attributable" ] || exit 1
    exit 0 ;;
  *" localdev.evidence remove "*)
    fail_if remove
    printf '0\n' > "$STUB_DIR/evidence"
    exit 0 ;;
  *" --entrypoint python admin "*) fail_if evidence; cat "$STUB_DIR/evidence"; exit 0 ;;
  *" run --rm "*)
    for op in $*; do
      case "$op" in
        demo-reset-check) fail_if "$op"; cat "$STUB_DIR/plan"; exit 0 ;;
        demo-reset-services) fail_if "$op"; cat "$STUB_DIR/services" 2>/dev/null; exit 0 ;;
        demo-*) fail_if "$op"; exit 0 ;;
      esac
    done ;;
  *" stop "*) fail_if stop; exit 0 ;;
  *" up "*) fail_if up; exit 0 ;;
  *" build "*) fail_if build; exit 0 ;;
  *" down "*) fail_if down; exit 0 ;;
esac
exit 0
"""


class Wrapper:
    def __init__(self, base):
        self.base = base
        self.stub = base / "stub"
        self.stub.mkdir()
        (base / "bin").mkdir()
        docker = base / "bin/docker"
        docker.write_text(STUB)
        docker.chmod(0o755)
        (base / "scripts").mkdir()
        shutil.copy2(SCRIPT, base / "scripts/demo.sh")
        python = base / "synthetic/.venv/bin/python"
        python.parent.mkdir(parents=True)
        python.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$STUB_DIR/python"\nexit ${FIXTURE_EXIT:-0}\n'
        )
        python.chmod(0o755)
        self.config = base / ".env.compose-demo"
        (self.stub / "plan").write_text("start\n")
        (self.stub / "ps").write_text("postgres\nmailpit\n")
        (self.stub / "ps-0").write_text("postgres\nmailpit\napi\nworkflow\nfrontend\n")
        (self.stub / "evidence").write_text("0\n")
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("SYNCRAI_", "COMPOSE_"))
        }
        self.env.update(
            PATH=str(base / "bin") + os.pathsep + os.environ["PATH"],
            STUB_DIR=str(self.stub),
            TMPDIR=str(base),
        )

    def run(self, *args, **env):
        return subprocess.run(
            ["sh", str(self.base / "scripts/demo.sh"), *args],
            env={**self.env, **env},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def calls(self):
        path = self.stub / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def claim(self, journal=False):
        self.config.mkdir(mode=0o700, exist_ok=True)
        path = self.config / "demo-claim.json"
        path.write_text("{}")
        path.chmod(0o600)
        if journal:
            (self.config / "reset-state.json").write_text("{}")

    def fail(self, *names):
        (self.stub / "fail").write_text("\n".join(names) + "\n")

    def operations(self):
        """The ordered story of a reset: services, checks and admin operations."""
        story = []
        for call in self.calls():
            operation = re.search(r"(demo-[a-z-]+)", call)
            if operation:
                story.append(operation.group(1))
            elif " stop " in call:
                story.append("stop")
            elif " up " in call:
                story.append("up " + call.split("120 ", 1)[-1])
            elif "--entrypoint python" in call:
                story.append("evidence")
            elif call.startswith("ps ") and "volume=" in call:
                story.append("holders")
            elif call.startswith("ps "):
                story.append("ps")
            elif call.startswith("volume inspect"):
                story.append("volume")
        return story


@pytest.fixture
def wrapper(tmp_path):
    return Wrapper(tmp_path)


RESET = ("reset", "--confirm", "xsyncrai_demo")


def test_every_compose_call_names_the_fixed_project(wrapper):
    wrapper.claim()
    assert wrapper.run(*RESET).returncode == 0
    compose = [
        c for c in wrapper.calls() if c.startswith("compose ") and "version" not in c
    ]
    assert compose
    assert all(
        c.startswith(f"compose --project-name {PROJECT} --file ") for c in compose
    )
    assert all(
        f"label=com.docker.compose.project={PROJECT}" in c or "volume=" in c
        for c in wrapper.calls()
        if c.startswith("ps ")
    )


def test_script_holds_the_fixed_constants():
    text = SCRIPT.read_text()
    assert "PROJECT=xsyncrai-demo\n" in text
    assert 'CONFIG_DIR="$ROOT/.env.compose-demo"\n' in text
    assert "DATABASE=xsyncrai_demo\n" in text


@pytest.mark.parametrize(
    "variable, value",
    [
        ("SYNCRAI_CONFIG_DIR", "/tmp/other"),
        ("COMPOSE_PROJECT_NAME", "xsyncrai-local"),
        ("COMPOSE_FILE", "other.yaml"),
    ],
)
@pytest.mark.parametrize(
    "command", [("setup",), ("accounts",), ("status",), ("down",), RESET]
)
def test_target_overrides_refuse_with_no_docker_call(wrapper, variable, value, command):
    result = wrapper.run(*command, **{variable: value})
    assert result.returncode == 3 and "selects another target" in result.stderr
    assert wrapper.calls() == [] and not wrapper.config.exists()


@pytest.mark.parametrize(
    "arguments",
    [
        ("setup", "--host", "other"),
        ("setup", "--database", "xsyncrai"),
        ("status", "extra"),
        ("reset",),
        ("reset", "--confirm"),
        ("reset", "--force"),
        ("reset", "--confirm", "xsyncrai_demo", "--force"),
        ("unknown",),
        (),
    ],
)
def test_target_arguments_and_bad_usage_exit_with_no_docker_call(wrapper, arguments):
    assert wrapper.run(*arguments).returncode == 2
    assert wrapper.calls() == []


@pytest.mark.parametrize("confirmation", ["xsyncrai", "yes", "XSYNCRAI_DEMO", ""])
def test_wrong_confirmation_refuses_with_no_docker_call(wrapper, confirmation):
    wrapper.claim()
    result = wrapper.run("reset", "--confirm", confirmation)
    assert result.returncode == 3 and "reset confirmation" in result.stderr
    assert wrapper.calls() == []


@pytest.mark.parametrize("port", ["0", "70000", "abc", "1;rm"])
def test_only_valid_port_numbers_are_accepted(wrapper, port):
    result = wrapper.run("status", SYNCRAI_DEMO_DB_PORT=port)
    assert result.returncode == 3 and "invalid port" in result.stderr
    assert wrapper.calls() == []


def test_port_overrides_reach_compose_and_ignore_ordinary_settings(wrapper):
    wrapper.claim()
    environment = wrapper.base / "bin/docker"
    environment.write_text(
        STUB.replace(
            'printf \'%s\\n\' "$*" >> "$STUB_DIR/calls"',
            'printf \'%s\\n\' "$*" >> "$STUB_DIR/calls"\nprintf "%s %s %s\\n" "$SYNCRAI_DB_PORT" "$SYNCRAI_UI_PORT" "$SYNCRAI_CONFIG_DIR" >> "$STUB_DIR/env"',
        )
    )
    wrapper.run(
        "status",
        SYNCRAI_DEMO_DB_PORT="6543",
        SYNCRAI_DB_PORT="5433",
        SYNCRAI_UI_PORT="5173",
    )
    assert f"6543 5183 {wrapper.config}" in (wrapper.stub / "env").read_text()


# ----- preflight order --------------------------------------------------------------------------
def test_missing_fixture_tool_makes_no_docker_call_and_no_folder(wrapper):
    (wrapper.base / "synthetic/.venv/bin/python").unlink()
    result = wrapper.run("setup")
    assert result.returncode == 3 and "synthetic/.venv" in result.stderr
    assert wrapper.calls() == [] and not wrapper.config.exists()


def test_fixture_failure_makes_no_docker_call_and_no_folder(wrapper):
    result = wrapper.run("setup", FIXTURE_EXIT="1")
    assert result.returncode == 3 and "fixture inventory" in result.stderr
    assert wrapper.calls() == [] and not wrapper.config.exists()


def test_unavailable_docker_creates_no_folder(wrapper):
    wrapper.fail("info")
    result = wrapper.run("setup")
    assert result.returncode == 3 and "Docker is unavailable" in result.stderr
    assert not wrapper.config.exists()
    assert not any(" up " in c or " build " in c for c in wrapper.calls())


def test_ordinary_profile_refuses_before_docker(wrapper):
    wrapper.config.mkdir()
    (wrapper.config / ".env.database-compose.json").write_text("{}")
    for command in (("setup",), ("accounts",), RESET):
        result = wrapper.run(*command)
        assert result.returncode == 3 and "ordinary profile" in result.stderr
    assert wrapper.calls() == []


def test_folder_with_files_and_no_claim_refuses_before_docker(wrapper):
    wrapper.config.mkdir()
    (wrapper.config / "other").write_text("x")
    assert "private claim" in wrapper.run("setup").stderr
    assert "private claim" in wrapper.run(*RESET).stderr
    assert wrapper.calls() == [] and sorted(
        p.name for p in wrapper.config.iterdir()
    ) == ["other"]


def test_linked_private_folder_refuses(wrapper, tmp_path):
    other = tmp_path / "elsewhere"
    other.mkdir()
    wrapper.config.symlink_to(other)
    assert wrapper.run("setup").returncode == 3
    assert wrapper.run(*RESET).returncode == 3
    assert wrapper.calls() == []


def test_loose_claim_refuses_before_docker(wrapper):
    wrapper.claim()
    (wrapper.config / "demo-claim.json").chmod(0o644)
    result = wrapper.run("setup")
    assert result.returncode == 3 and "not private" in result.stderr
    assert wrapper.calls() == []


@pytest.mark.parametrize("command", ["setup", "accounts"])
def test_journal_refuses_setup_and_accounts_before_docker(wrapper, command):
    wrapper.claim(journal=True)
    result = wrapper.run(command)
    assert result.returncode == 3 and "reset incomplete" in result.stderr
    assert wrapper.calls() == []


def test_setup_order_keeps_mutations_after_preflight(wrapper):
    assert wrapper.run("setup").returncode == 0
    story = wrapper.operations()
    python_calls = (wrapper.stub / "python").read_text().splitlines()
    assert (
        "stage" in python_calls[0]
        and "check-output" in python_calls[1]
        and "publish" in python_calls[2]
    )
    assert (
        story.index("demo-bootstrap")
        < story.index("demo-preflight")
        < story.index("demo-provision")
        < story.index("demo-accounts")
    )
    scanner_up = next(
        i for i, s in enumerate(story) if s.startswith("up ") and "scanner" in s
    )
    up = next(
        i
        for i, s in enumerate(story)
        if s.startswith("up ") and "postgres mailpit api" in s
    )
    assert story.index("demo-bootstrap") < scanner_up < story.index("demo-preflight")
    assert story.index("demo-bootstrap") < up < story.index("demo-preflight")
    assert "postgres mailpit api" in story[up]


def test_failed_preflight_reaches_no_mutation_or_publish(wrapper):
    wrapper.fail("demo-preflight")
    assert wrapper.run("setup").returncode != 0
    story = wrapper.operations()
    assert "demo-provision" not in story and "demo-accounts" not in story
    assert "publish" not in (wrapper.stub / "python").read_text()


def test_accounts_skips_fixture_work(wrapper):
    (wrapper.base / "synthetic/.venv/bin/python").unlink()
    assert wrapper.run("accounts").returncode == 0
    assert "demo-accounts" in wrapper.operations()


def test_files_makes_no_docker_call_and_says_not_submitted(wrapper):
    result = wrapper.run("files")
    assert result.returncode == 0 and "not submitted" in result.stdout
    assert wrapper.calls() == []


def test_status_states_the_limit(wrapper):
    wrapper.claim()
    result = wrapper.run("status")
    assert result.returncode == 0 and "None has been submitted" in result.stdout


def test_status_reports_the_pdf_toolchain_limit(wrapper):
    wrapper.claim()
    output = wrapper.base / "output/demo"
    output.mkdir(parents=True)
    (output / "manifest.json").write_text('{"pdf_bytes_compared_with_golden": true}')
    assert "Limit:" not in wrapper.run("status").stdout
    (output / "manifest.json").write_text(
        '{\n  "pdf_bytes_compared_with_golden": false\n}'
    )
    assert "PDF bytes were not compared" in wrapper.run("status").stdout


def test_passwords_are_not_in_git():
    root = SCRIPT.parents[1]
    tracked = subprocess.run(
        ["git", "ls-files", "--", "*demo-owners*", "*demo-claim*", ".env.compose-demo"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert tracked == ""


def test_setup_status_failure_is_reported(wrapper):
    wrapper.fail("demo-status")
    assert wrapper.run("setup").returncode != 0


# ----- reset order and failure actions -----------------------------------------------------------
HAPPY = [
    "up postgres",
    "demo-reset-check",
    "ps",
    "demo-reset-begin",
    "stop",
    "ps",
    "holders",
    "holders",
    "demo-reset-fence",
    "volume",
    "volume",
    "evidence",
    "ps",
    "holders",
    "holders",
    "demo-reset-mark-replacing",
    "demo-reset-create",
    "demo-reset-drop",
    "demo-reset-rename",
    "demo-reset-mark-replaced",
    "stop",
    "volume",
    "volume",
    "evidence",
    "ps",
    "holders",
    "holders",
    "demo-reset-initialize",
    "demo-reset-services",
    "up api workflow frontend",
    "demo-reset-finish",
]


def test_reset_runs_the_exact_protocol_order(wrapper):
    wrapper.claim()
    (wrapper.stub / "services").write_text("api workflow frontend\n")
    result = wrapper.run(*RESET)
    assert result.returncode == 0, result.stderr
    assert wrapper.operations() == HAPPY


def test_recorded_services_are_those_running_at_the_start(wrapper):
    wrapper.claim()
    wrapper.run(*RESET)
    begin = next(c for c in wrapper.calls() if "demo-reset-begin" in c)
    assert begin.endswith("--services api workflow frontend")


def test_every_destructive_step_passes_the_confirmation(wrapper):
    wrapper.claim()
    wrapper.run(*RESET)
    for call in wrapper.calls():
        if "demo-reset-" in call:
            assert "--confirm xsyncrai_demo" in call


def test_final_count_comes_after_the_fence_and_is_read_only(wrapper):
    wrapper.claim()
    wrapper.run(*RESET)
    story = wrapper.operations()
    assert (
        story.index("demo-reset-fence")
        < story.index("evidence")
        < story.index("demo-reset-drop")
    )
    counts = [c for c in wrapper.calls() if "--entrypoint python" in c]
    assert len(counts) == 2
    assert all(
        f"{PROJECT}_quarantine:/scan/quarantine:ro" in c
        and f"{PROJECT}_evidence:/scan/evidence:ro" in c
        for c in counts
    )


def test_post_check_comes_before_initialization(wrapper):
    wrapper.claim()
    wrapper.run(*RESET)
    story = wrapper.operations()
    assert (
        story.index("demo-reset-rename")
        < len(story) - 1 - story[::-1].index("evidence")
        < story.index("demo-reset-initialize")
    )


RELEASED = ["demo-reset-lift", "demo-reset-services", "demo-reset-finish"]


def assert_released(wrapper):
    story = wrapper.operations()
    assert [s for s in story if s in RELEASED] == RELEASED
    assert story.index("demo-reset-lift") < story.index("demo-reset-finish")
    for step in (
        "demo-reset-create",
        "demo-reset-drop",
        "demo-reset-rename",
        "demo-reset-mark-replacing",
    ):
        assert step not in story


@pytest.mark.parametrize(
    "failure, message",
    [
        ("stop", "services did not stop"),
        ("demo-reset-fence", "database fence"),
        ("evidence", "evidence count failed"),
        ("volume", "evidence count failed"),
        ("holders", "another writer is running"),
    ],
)
def test_failures_before_the_destructive_point_release(wrapper, failure, message):
    wrapper.claim()
    wrapper.fail(failure)
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and message in result.stderr
    assert_released(wrapper)


def test_evidence_files_refuse_and_release_with_a_count_only(wrapper):
    wrapper.claim()
    (wrapper.stub / "evidence").write_text("3\n")
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "3 evidence files exist" in result.stderr
    assert_released(wrapper)


def test_unexpected_running_service_refuses_and_releases(wrapper):
    wrapper.claim()
    (wrapper.stub / "ps").write_text("postgres\napi\n")
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "another writer" in result.stderr
    assert_released(wrapper)


def test_foreign_volume_refuses_and_releases(wrapper):
    wrapper.claim()
    result = wrapper.run(*RESET, STUB_VOLUME_OWNER="other-project")
    assert result.returncode == 3 and "evidence count failed" in result.stderr
    assert_released(wrapper)


def test_service_started_after_the_fence_fails_the_repeat_check(wrapper):
    wrapper.claim()
    (wrapper.stub / "ps-2").write_text("postgres\napi\n")
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "another writer" in result.stderr
    assert_released(wrapper)


@pytest.mark.parametrize("failure", ["demo-reset-lift", "demo-reset-finish"])
def test_incomplete_release_keeps_the_journal_and_says_so(wrapper, failure):
    wrapper.claim()
    (wrapper.stub / "evidence").write_text("1\n")
    wrapper.fail(failure)
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "journal kept; rerun reset" in result.stderr
    story = wrapper.operations()
    if failure == "demo-reset-lift":
        assert "demo-reset-finish" not in story


def test_failed_service_restart_keeps_the_journal(wrapper):
    wrapper.claim()
    (wrapper.stub / "evidence").write_text("1\n")
    (wrapper.stub / "services").write_text("api\n")
    original = (wrapper.base / "bin/docker").read_text()
    (wrapper.base / "bin/docker").write_text(
        original.replace(
            '*" up "*) fail_if up; exit 0 ;;',
            '*" up "*) case "$args" in *" api "*) exit 1 ;; esac; exit 0 ;;',
        )
    )
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "journal kept" in result.stderr
    assert "demo-reset-finish" not in wrapper.operations()


@pytest.mark.parametrize(
    "failure",
    [
        "demo-reset-mark-replacing",
        "demo-reset-create",
        "demo-reset-drop",
        "demo-reset-rename",
        "demo-reset-mark-replaced",
        "demo-reset-initialize",
    ],
)
def test_failures_after_the_destructive_point_stay_fenced(wrapper, failure):
    wrapper.claim()
    wrapper.fail(failure)
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "journal kept" in result.stderr
    story = wrapper.operations()
    assert "demo-reset-lift" not in story and "demo-reset-finish" not in story


def test_late_evidence_stops_before_initialization(wrapper):
    wrapper.claim()
    counts = wrapper.base / "bin/docker"
    counts.write_text(
        STUB.replace(
            'fail_if evidence; cat "$STUB_DIR/evidence"; exit 0 ;;',
            'n=$(cat "$STUB_DIR/n" 2>/dev/null || echo 0); printf "%s" "$((n+1))" > "$STUB_DIR/n"; if [ "$n" = 0 ]; then echo 0; else echo 1; fi; exit 0 ;;',
        )
    )
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "evidence files appeared" in result.stderr
    story = wrapper.operations()
    assert "demo-reset-initialize" not in story and "demo-reset-finish" not in story
    assert "demo-reset-lift" not in story
    assert not any(s.startswith("up api") for s in story)


@pytest.mark.parametrize(
    "plan, expected_first, absent",
    [
        ("quiesce", "stop", ["demo-reset-begin"]),
        ("redo", "stop", ["demo-reset-begin"]),
        (
            "rename",
            "demo-reset-rename",
            ["demo-reset-begin", "demo-reset-fence", "demo-reset-drop"],
        ),
        (
            "postcheck",
            "stop",
            [
                "demo-reset-begin",
                "demo-reset-fence",
                "demo-reset-drop",
                "demo-reset-rename",
            ],
        ),
    ],
)
def test_rerun_resumes_from_the_state_table(wrapper, plan, expected_first, absent):
    wrapper.claim()
    (wrapper.stub / "plan").write_text(plan + "\n")
    (wrapper.stub / "ps-0").unlink()
    result = wrapper.run(*RESET)
    assert result.returncode == 0, result.stderr
    story = wrapper.operations()
    assert story[story.index("demo-reset-check") + 1] == expected_first
    for step in absent:
        assert step not in story
    assert story[-1] == "demo-reset-finish"


def test_redo_failure_stays_fenced(wrapper):
    wrapper.claim()
    (wrapper.stub / "plan").write_text("redo\n")
    (wrapper.stub / "ps-0").unlink()
    (wrapper.stub / "evidence").write_text("1\n")
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "point of no return" in result.stderr
    assert "demo-reset-lift" not in wrapper.operations()


def test_failed_proof_stops_before_any_change(wrapper):
    wrapper.claim()
    wrapper.fail("demo-reset-check")
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "target proof" in result.stderr
    assert wrapper.operations() == ["up postgres", "demo-reset-check"]


def test_unknown_plan_refuses(wrapper):
    wrapper.claim()
    (wrapper.stub / "plan").write_text("something\n")
    assert wrapper.run(*RESET).returncode == 3
    assert "demo-reset-begin" not in wrapper.operations()


def test_no_file_removal_or_volume_removal_exists():
    text = SCRIPT.read_text()
    code = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    assert (
        "volume rm" not in code
        and "--volumes" not in code
        and "prune" not in code.replace("-prune", "")
    )
    removals = re.findall(r"rm -rf? [^\n]*", code)
    assert all("TAKEOVER" in r or "LOCK" in r or "STAGING" in r for r in removals), (
        removals
    )
    assert "docker rm" not in code


def test_ordinary_scripts_never_invoke_the_demo():
    root = SCRIPT.parents[1]
    for path in (
        "scripts/compose.sh",
        "scripts/compose-verify.sh",
        "scripts/compose-cleanup.sh",
        "compose.yaml",
        "backend/Dockerfile",
        "backend/application.py",
    ):
        text = (root / path).read_text()
        assert "demo.sh" not in text and "demo-" not in text.replace("demo-runs", ""), (
            path
        )


def test_demo_does_not_add_runtime_identity_bypass():
    # 022 intentionally extends ordinary runtime intake. Check the invariant
    # directly rather than freezing all future source against a historical commit.
    root = SCRIPT.parents[1]
    for path in (root / "backend/src").rglob("*.py"):
        source = path.read_text()
        assert "owner@alder-demo.test" not in source
        assert "owner@birch-demo.test" not in source
        assert "xsyncrai_demo" not in source


def lock_value(pid, start=None):
    host = subprocess.run(["hostname"], capture_output=True, text=True).stdout.strip()
    if start is None:
        start = subprocess.run(
            [
                "sh",
                "-c",
                f"LC_ALL=C ps -o lstart= -p {pid} | sed 's/^ *//;s/ *$//;s/[: ]/_/g'",
            ],
            capture_output=True,
            text=True,
        ).stdout.strip()
    return f"{host}:{pid}:{start}"


@pytest.fixture
def live_process():
    process = subprocess.Popen(["sleep", "60"])
    yield process
    process.kill()
    process.wait()


def dead_pid():
    process = subprocess.Popen(["true"])
    process.wait()
    return process.pid


@pytest.mark.parametrize("command", [RESET, ("setup",), ("accounts",), ("down",)])
def test_live_holder_keeps_the_lock_and_others_get_busy(wrapper, live_process, command):
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    value = lock_value(live_process.pid)
    lock.symlink_to(value)
    result = wrapper.run(*command)
    assert result.returncode == 3 and "busy" in result.stderr
    assert os.readlink(lock) == value
    assert not (wrapper.config / ".demo-lock.takeover").is_symlink()
    assert not any(
        " stop " in c or "demo-reset-begin" in c or "demo-provision" in c
        for c in wrapper.calls()
    )


def test_stale_lock_is_replaced_and_released(wrapper):
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    lock.symlink_to(lock_value(dead_pid(), "dead"))
    result = wrapper.run(*RESET)
    assert result.returncode == 0 and "Replaced a lock" in result.stdout
    assert not lock.is_symlink()


def test_reused_process_id_is_treated_as_stale(wrapper, live_process):
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    lock.symlink_to(lock_value(live_process.pid, "an_earlier_start_time"))
    assert wrapper.run(*RESET).returncode == 0


@pytest.mark.parametrize(
    "value",
    [
        "another-host:1:start",
        "garbled",
        lambda: lock_value("notanumber", "x"),
    ],
)
def test_uncertain_holder_counts_as_live(wrapper, value):
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    text = value() if callable(value) else value
    lock.symlink_to(text)
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "busy" in result.stderr
    assert os.readlink(lock) == text


def test_takeover_holder_excludes_a_second_judge(wrapper, live_process):
    """Two operators cannot both judge a stale lock, so neither can overwrite a fresh one."""
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    stale = lock_value(dead_pid(), "dead")
    lock.symlink_to(stale)
    takeover = wrapper.config / ".demo-lock.takeover"
    takeover.symlink_to(lock_value(live_process.pid))
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "busy" in result.stderr
    assert os.readlink(lock) == stale


def test_interrupted_takeover_refuses_and_names_the_file(wrapper):
    wrapper.claim()
    (wrapper.config / ".demo-lock").symlink_to(lock_value(dead_pid(), "dead"))
    (wrapper.config / ".demo-lock.takeover").symlink_to(lock_value(dead_pid(), "dead"))
    result = wrapper.run(*RESET)
    assert result.returncode == 3 and "takeover was interrupted" in result.stderr


def test_release_never_removes_another_holders_lock(wrapper, live_process):
    """If the lock is somehow not ours on exit, it stays."""
    wrapper.claim()
    other = lock_value(live_process.pid)
    docker = wrapper.base / "bin/docker"
    docker.write_text(
        STUB.replace(
            '*" stop "*) fail_if stop; exit 0 ;;',
            f'*" stop "*) rm -f "{wrapper.config}/.demo-lock"; ln -s "{other}" "{wrapper.config}/.demo-lock"; exit 0 ;;',
        )
    )
    wrapper.run(*RESET)
    assert os.readlink(wrapper.config / ".demo-lock") == other


def test_concurrent_stale_takeovers_leave_one_owner(wrapper):
    """Several wrappers race for one stale lock: none steals from another live holder."""
    wrapper.claim()
    lock = wrapper.config / ".demo-lock"
    lock.symlink_to(lock_value(dead_pid(), "dead"))
    docker = wrapper.base / "bin/docker"
    docker.write_text(
        STUB.replace(
            '*" stop "*) fail_if stop; exit 0 ;;', '*" stop "*) sleep 2; exit 0 ;;'
        )
    )
    processes = [
        subprocess.Popen(
            ["sh", str(wrapper.base / "scripts/demo.sh"), *RESET],
            env=wrapper.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(4)
    ]
    time.sleep(0.2)
    results = [process.communicate(timeout=60) for process in processes]
    codes = [process.returncode for process in processes]
    assert codes.count(0) == 1, (codes, results)
    assert all(
        "busy" in err for code, (_, err) in zip(codes, results, strict=True) if code
    )
    assert not lock.is_symlink()


def test_workflow_worker_is_quiesced_and_recorded_for_reset(wrapper):
    wrapper.claim()
    (wrapper.stub / "ps-0").write_text(
        "postgres\napi\nworkflow\nworkflow-worker\nfrontend\n"
    )
    result = wrapper.run(*RESET)
    assert result.returncode == 0, result.stderr
    calls = wrapper.calls()
    assert any(
        "stop api workflow workflow-worker sync-worker frontend" in c for c in calls
    )
    assert any("--services api workflow workflow-worker frontend" in c for c in calls)


def test_sync_worker_is_quiesced_and_recorded_for_reset(wrapper):
    wrapper.claim()
    (wrapper.stub / "ps-0").write_text(
        "postgres\napi\nworkflow\nsync-worker\nfrontend\n"
    )
    assert wrapper.run(*RESET).returncode == 0
    calls = wrapper.calls()
    assert any(
        "stop api workflow workflow-worker sync-worker frontend" in c for c in calls
    )
    assert any("--services api workflow sync-worker frontend" in c for c in calls)
