"""Test suite for Goadspark.

Every CLI test runs goadspark.py as a subprocess with HOME pointed at a fresh
temporary directory, so the suite never touches a real ~/.goadspark.json and
runs offline with no third-party runtime dependencies.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "goadspark.py"
DEMO = ROOT / "demo_goadspark.py"

sys.path.insert(0, str(ROOT))
import goadspark  # noqa: E402  (module lives at the project root)


class Result:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.out = out
        self.err = err


@pytest.fixture
def home(tmp_path: Path) -> Path:
    isolated = tmp_path / "home"
    isolated.mkdir()
    return isolated


def run(home: Path, *args: str) -> Result:
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["NO_COLOR"] = "1"
    proc = subprocess.run(
        [sys.executable, str(TOOL), *args],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return Result(proc.returncode, proc.stdout, proc.stderr)


def store_file(home: Path) -> Path:
    return home / ".goadspark.json"


def read_store(home: Path) -> dict:
    return json.loads(store_file(home).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# F6 — dispatch, help, exit codes
# ---------------------------------------------------------------------------
def test_root_help_lists_every_subcommand_and_shows_the_alias(home: Path) -> None:
    result = run(home, "--help")
    assert result.code == 0
    assert "estimate-goad (estimate-goat)" in result.out
    for command in ("log-pair", "schedule", "status"):
        assert command in result.out


def test_alias_help_resolves_to_the_estimator_subparser(home: Path) -> None:
    alias = run(home, "estimate-goat", "--help")
    canonical = run(home, "estimate-goad", "--help")
    assert alias.code == 0
    assert alias.out == canonical.out
    assert "--shoulder" in alias.out and "--span" in alias.out


@pytest.mark.parametrize("args", [(), ("bogus-command",)])
def test_missing_or_unknown_subcommand_exits_2(home: Path, args: tuple[str, ...]) -> None:
    result = run(home, *args)
    assert result.code == 2
    assert result.out == ""
    assert "usage:" in result.err


# ---------------------------------------------------------------------------
# F1 — estimator
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "shoulder,span,balance,ratio,verdict",
    [
        ("140", "120", "101.8", "0.54", "handle-heavy"),
        ("140", "200", "77.8", "0.41", "balanced"),
        ("140", "280", "63.0", "0.33", "tip-heavy"),
    ],
)
def test_estimator_length_balance_and_verdict(home: Path, shoulder: str, span: str,
                                               balance: str, ratio: str, verdict: str) -> None:
    result = run(home, "estimate-goad", "--shoulder", shoulder, "--span", span)
    assert result.code == 0
    assert "189.0 cm" in result.out
    assert f"{balance} cm from grip" in result.out
    assert ratio in result.out
    assert verdict in result.out


def test_estimator_is_stateless_and_writes_no_store(home: Path) -> None:
    assert run(home, "estimate-goad", "--shoulder", "140", "--span", "200").code == 0
    assert not store_file(home).exists()


def test_estimate_goat_alias_prints_identical_output(home: Path) -> None:
    canonical = run(home, "estimate-goad", "--shoulder", "140", "--span", "200")
    alias = run(home, "estimate-goat", "--shoulder", "140", "--span", "200")
    assert alias.code == 0
    assert alias.out == canonical.out


@pytest.mark.parametrize(
    "args,option,range_text",
    [
        (("estimate-goad", "--shoulder", "90", "--span", "200"), "--shoulder", "100-190"),
        (("estimate-goad", "--shoulder", "140", "--span", "400"), "--span", "100-300"),
        (("estimate-goad", "--shoulder", "140"), "--span", None),
    ],
)
def test_estimator_usage_errors_exit_2(home: Path, args: tuple[str, ...], option: str,
                                       range_text: str | None) -> None:
    result = run(home, *args)
    assert result.code == 2
    assert option in result.err
    if range_text:
        assert range_text in result.err


# ---------------------------------------------------------------------------
# F2 — pair log
# ---------------------------------------------------------------------------
def test_log_pair_confirmation_echoes_id_date_note_and_rest_flag(home: Path) -> None:
    result = run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "2",
                 "--note", "long pull, muddy")
    assert result.code == 0
    assert "entry id" in result.out
    assert "1" in result.out
    assert dt.date.today().isoformat() in result.out
    assert "long pull, muddy" in result.out
    assert "REST" in result.out

    stored = read_store(home)
    assert stored["version"] == 1
    assert stored["pair_log"][0]["flag"] == "REST"


def test_log_pair_without_note_prints_no_note_line_and_flags_watch(home: Path) -> None:
    result = run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "3",
                 "--date", "2024-05-01")
    assert result.code == 0
    assert "2024-05-01" in result.out
    assert "WATCH" in result.out
    assert "note" not in result.out
    assert read_store(home)["pair_log"][0]["note"] == ""


def test_log_pair_stamina_4_has_no_warning_and_empty_flag(home: Path) -> None:
    result = run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "4")
    assert result.code == 0
    assert "warning" not in result.out
    assert read_store(home)["pair_log"][0]["flag"] == ""


@pytest.mark.parametrize(
    "args,needle",
    [
        (("log-pair", "--pair", "Bess,Duke", "--stamina", "0"), "stamina"),
        (("log-pair", "--pair", "Bess,Duke", "--stamina", "6"), "stamina"),
        (("log-pair", "--pair", "Bess,Duke", "--stamina", "3", "--date", "2024-13-40"), "date"),
        (("log-pair", "--pair", "Bess,Bess", "--stamina", "3"), "different"),
        (("log-pair", "--pair", "Bess", "--stamina", "3"), "two ox names"),
    ],
)
def test_log_pair_validation_errors_exit_2_and_leave_the_store_untouched(
    home: Path, args: tuple[str, ...], needle: str
) -> None:
    assert run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "5",
               "--date", "2024-04-02").code == 0
    before = store_file(home).read_bytes()

    result = run(home, *args)
    assert result.code == 2
    assert needle in result.err
    assert "Traceback" not in result.err
    assert store_file(home).read_bytes() == before


def test_third_entry_preserves_the_earlier_entries(home: Path) -> None:
    for stamina in ("4", "3", "2"):
        assert run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", stamina).code == 0
    entries = read_store(home)["pair_log"]
    assert [entry["id"] for entry in entries] == [1, 2, 3]
    assert [entry["stamina"] for entry in entries] == [4, 3, 2]


# ---------------------------------------------------------------------------
# F4 — store
# ---------------------------------------------------------------------------
def test_store_is_created_under_home_with_version_1(home: Path) -> None:
    assert run(home, "log-pair", "--pair", "Fern,Ash", "--stamina", "5").code == 0
    assert store_file(home).exists()
    assert read_store(home)["version"] == 1
    assert sorted(path.name for path in home.iterdir()) == [".goadspark.json"]


def test_invalid_json_is_reported_without_a_traceback_and_left_untouched(home: Path) -> None:
    store_file(home).write_text("not json at all", encoding="utf-8")
    result = run(home, "status")
    assert result.code == 1
    assert "store is unreadable" in result.err
    assert "Traceback" not in result.err
    assert result.out == ""
    assert store_file(home).read_text(encoding="utf-8") == "not json at all"


def test_every_command_validates_a_corrupt_store_first(home: Path) -> None:
    store_file(home).write_text("{", encoding="utf-8")
    for args in (("status",), ("estimate-goad", "--shoulder", "140", "--span", "200"),
                 ("schedule",), ("log-pair", "--pair", "Bess,Duke", "--stamina", "3")):
        result = run(home, *args)
        assert result.code == 1, args
        assert "store is unreadable" in result.err


def test_wrong_store_shape_names_pair_log(home: Path) -> None:
    store_file(home).write_text('{"version": 1, "pair_log": "oops", "yokes": []}',
                                encoding="utf-8")
    result = run(home, "status")
    assert result.code == 1
    assert "pair_log" in result.err
    assert "Traceback" not in result.err


def test_store_with_an_unsupported_version_is_rejected(home: Path) -> None:
    store_file(home).write_text('{"version": 99, "pair_log": [], "yokes": []}', encoding="utf-8")
    result = run(home, "status")
    assert result.code == 1
    assert "version" in result.err


# ---------------------------------------------------------------------------
# F5 — status
# ---------------------------------------------------------------------------
def test_status_shows_latest_entry_per_pair_and_the_yokes_section(home: Path) -> None:
    assert run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "5",
               "--date", "2024-04-02").code == 0
    assert run(home, "log-pair", "--pair", "Duke,Bess", "--stamina", "2",
               "--date", "2024-05-03").code == 0
    assert run(home, "schedule", "--yoke", "y1", "--last", "2024-05-01",
               "--wear", "watch").code == 0

    result = run(home, "status")
    assert result.code == 0
    pair_lines = [line for line in result.out.splitlines() if "Bess + Duke" in line]
    assert len(pair_lines) == 1
    assert "2/5" in pair_lines[0]
    assert "REST" in pair_lines[0]
    assert "2024-05-03" in pair_lines[0]

    yoke_lines = [line for line in result.out.splitlines() if line.strip().startswith("y1")]
    assert len(yoke_lines) == 1
    assert "watch" in yoke_lines[0]
    assert "2024-05-31" in yoke_lines[0]


def test_status_sorts_pairs_alphabetically_and_yokes_by_next_due(home: Path) -> None:
    assert run(home, "log-pair", "--pair", "Fern,Ash", "--stamina", "4").code == 0
    assert run(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "4").code == 0
    assert run(home, "schedule", "--yoke", "y-late", "--last", "2024-05-01",
               "--wear", "ok").code == 0
    assert run(home, "schedule", "--yoke", "y-soon", "--last", "2024-05-01",
               "--wear", "replace").code == 0

    out = run(home, "status").out
    assert out.index("Ash + Fern") < out.index("Bess + Duke")
    assert out.index("y-soon") < out.index("y-late")


def test_status_on_an_empty_store_names_both_commands_and_exits_0(home: Path) -> None:
    result = run(home, "status")
    assert result.code == 0
    assert "pairs (0)" in result.out
    assert "yokes (0)" in result.out
    assert "log-pair" in result.out
    assert "--yoke" in result.out and "--last" in result.out and "--wear" in result.out
    assert not store_file(home).exists()


# ---------------------------------------------------------------------------
# F3 — yoke inspection schedule
# ---------------------------------------------------------------------------
def test_schedule_record_reports_next_due_for_watch(home: Path) -> None:
    result = run(home, "schedule", "--yoke", "y1", "--last", "2024-05-01", "--wear", "watch")
    assert result.code == 0
    assert "2024-05-01" in result.out
    assert "watch" in result.out
    assert "2024-05-31" in result.out
    assert read_store(home)["yokes"] == [
        {"yoke_id": "y1", "last": "2024-05-01", "wear": "watch", "next_due": "2024-05-31"}
    ]


@pytest.mark.parametrize(
    "wear,next_due",
    [("ok", "2024-07-30"), ("watch", "2024-05-31"), ("replace", "2024-05-08")],
)
def test_schedule_wear_intervals(home: Path, wear: str, next_due: str) -> None:
    assert run(home, "schedule", "--yoke", "y1", "--last", "2024-05-01", "--wear", wear).code == 0
    assert read_store(home)["yokes"][0]["next_due"] == next_due


def test_schedule_listing_sorts_by_next_due_and_reports_due_state(home: Path) -> None:
    assert run(home, "schedule", "--yoke", "y-slow", "--last", "2024-05-01",
               "--wear", "ok").code == 0
    assert run(home, "schedule", "--yoke", "y-fast", "--last", "2024-05-01",
               "--wear", "replace").code == 0
    result = run(home, "schedule")
    assert result.code == 0
    lines = [line for line in result.out.splitlines() if line.strip()]
    body = [line for line in lines if line.strip().startswith("y-")]
    assert [line.split()[0] for line in body] == ["y-fast", "y-slow"]
    assert "overdue by" in body[0]
    assert "2024-05-08" in body[0] and "2024-07-30" in body[1]


@pytest.mark.parametrize(
    "args,missing",
    [
        (("--yoke", "y2", "--last", "2024-05-01"), ["--wear"]),
        (("--yoke", "y2"), ["--last", "--wear"]),
        (("--wear", "ok"), ["--yoke", "--last"]),
        (("--last", "2024-05-01"), ["--yoke", "--wear"]),
    ],
)
def test_schedule_partial_flags_are_usage_errors(home: Path, args: tuple[str, ...],
                                                 missing: list[str]) -> None:
    assert run(home, "schedule", "--yoke", "y1", "--last", "2024-04-01",
               "--wear", "ok").code == 0
    before = store_file(home).read_bytes()

    result = run(home, "schedule", *args)
    assert result.code == 2
    for option in missing:
        assert option in result.err
    assert store_file(home).read_bytes() == before
    assert "y2" not in run(home, "schedule").out


def test_schedule_upsert_replaces_the_existing_record(home: Path) -> None:
    assert run(home, "schedule", "--yoke", "y1", "--last", "2024-05-01",
               "--wear", "watch").code == 0
    result = run(home, "schedule", "--yoke", "y1", "--last", "2024-06-01", "--wear", "ok")
    assert result.code == 0
    assert "2024-08-30" in result.out

    yokes = read_store(home)["yokes"]
    assert len(yokes) == 1
    assert yokes[0] == {"yoke_id": "y1", "last": "2024-06-01", "wear": "ok",
                        "next_due": "2024-08-30"}


def test_schedule_listing_empty_state_invites_a_record(home: Path) -> None:
    result = run(home, "schedule")
    assert result.code == 0
    assert "no yokes recorded yet" in result.out
    for option in ("--yoke", "--last", "--wear"):
        assert option in result.out


def test_schedule_rejects_an_unknown_wear_grade(home: Path) -> None:
    result = run(home, "schedule", "--yoke", "y1", "--last", "2024-05-01", "--wear", "rusty")
    assert result.code == 2
    assert "--wear" in result.err
    assert not store_file(home).exists()


def test_schedule_rejects_a_malformed_last_date(home: Path) -> None:
    result = run(home, "schedule", "--yoke", "y1", "--last", "01/05/2024", "--wear", "ok")
    assert result.code == 2
    assert "--last" in result.err
    assert not store_file(home).exists()


# ---------------------------------------------------------------------------
# pure helpers
# ---------------------------------------------------------------------------
def test_estimate_helper_matches_the_documented_formula() -> None:
    estimate = goadspark.estimate_goad(140.0, 120.0)
    assert estimate.length_cm == 189.0
    assert estimate.balance_from_grip_cm == 101.8
    assert estimate.grip_ratio == 0.54
    assert estimate.verdict == "handle-heavy"


def test_canonical_pair_label_is_order_independent() -> None:
    assert goadspark.canonical_pair_label("Duke", "Bess") == "Bess + Duke"
    assert goadspark.canonical_pair_key("Duke", "Bess") == goadspark.canonical_pair_key("Bess", "Duke")


def test_due_note_is_humanised() -> None:
    today = dt.date(2024, 5, 1)
    assert goadspark.due_note(dt.date(2024, 5, 1), today) == "due today"
    assert goadspark.due_note(dt.date(2024, 5, 11), today) == "due in 10 days"
    assert goadspark.due_note(dt.date(2024, 4, 30), today) == "overdue by 1 day"


# ---------------------------------------------------------------------------
# F7 — scripted demo
# ---------------------------------------------------------------------------
def test_scripted_demo_passes_end_to_end(home: Path) -> None:
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["NO_COLOR"] = "1"
    proc = subprocess.run(
        [sys.executable, str(DEMO)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "FAIL" not in proc.stdout
    assert "checks passed" in proc.stdout


def test_store_and_its_parent_directory_are_created_on_first_write(tmp_path: Path) -> None:
    nested_home = tmp_path / "does" / "not" / "exist"
    assert not nested_home.exists()

    result = run(nested_home, "log-pair", "--pair", "Bess,Duke", "--stamina", "5")

    assert result.code == 0
    assert (nested_home / ".goadspark.json").exists()
