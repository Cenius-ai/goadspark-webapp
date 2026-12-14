#!/usr/bin/env python3
"""demo_goadspark.py — scripted, HOME-isolated end-to-end demo for Goadspark.

Drives the goadspark command line inside a throwaway HOME directory: the
estimator (and its estimate-goat alias), the pair log with stamina flags, the
yoke inspection schedule (record, list, partial-flag error) and the status
summary. Every assertion prints PASS or FAIL; the script exits 0 only when
every check passes.

The commands are executed by calling the tool's own CLI entry point,
goadspark.main(argv) — exactly the argv a shell would pass — with HOME pointed
at the temporary directory and stdout/stderr captured. No shell is
involved and no child process is started.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

TOOL = Path(__file__).resolve().parent / "goadspark.py"

# The estimator examples from the plan: length 189.0 at shoulder 140, and one
# input per verdict inside the 0.38-0.46 balance band.
ESTIMATE_CASES = (
    ("handle-heavy", "140", "120", "101.8", "0.54"),
    ("balanced", "140", "200", "77.8", "0.41"),
    ("tip-heavy", "140", "280", "63.0", "0.33"),
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import goadspark as TOOL_MODULE
    TOOL_LOAD_ERROR = ""
except (ImportError, SyntaxError, OSError) as exc:  # a missing/broken tool must FAIL, not crash
    TOOL_MODULE = None
    TOOL_LOAD_ERROR = f"could not load {TOOL.name}: {exc}"


class Demo:
    """Collects PASS/FAIL lines so one broken check does not hide the rest."""

    def __init__(self) -> None:
        self.total = 0
        self.failed = 0

    def check(self, name: str, ok: bool, expected: str = "", actual: str = "") -> bool:
        self.total += 1
        if ok:
            print(f"PASS  {name}")
            return True
        self.failed += 1
        print(f"FAIL  {name}")
        if expected or actual:
            print(f"      expected: {expected}")
            print(f"      actual:   {actual}")
        return False

    def expect_contains(self, name: str, text: str, needle: str) -> bool:
        return self.check(name, needle in text,
                          expected=f"output containing {needle!r}", actual=one_line(text))

    def expect_missing(self, name: str, text: str, needle: str) -> bool:
        return self.check(name, needle not in text,
                          expected=f"output without {needle!r}", actual=one_line(text))

    def expect_exit(self, name: str, result: tuple[int, str, str], code: int) -> bool:
        return self.check(name, result[0] == code, expected=f"exit code {code}",
                          actual=f"exit code {result[0]} (stderr: {one_line(result[2])})")

    def expect_equal(self, name: str, left: str, right: str) -> bool:
        return self.check(name, left == right, expected=one_line(right), actual=one_line(left))


def one_line(text: str, limit: int = 160) -> str:
    """Flatten multi-line output for a readable FAIL detail line."""
    flat = " | ".join(line.strip() for line in text.strip().splitlines() if line.strip())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


def run_tool(home: Path, *args: str) -> tuple[int, str, str]:
    """Run `goadspark <args>` with HOME pointed at *home*; return (code, stdout, stderr).

    The tool's CLI entry point is called directly with the same argv a shell
    would pass: no shell, no child process, no string interpolation.
    """
    module: Any = TOOL_MODULE
    if module is None:
        return 127, "", TOOL_LOAD_ERROR
    out = io.StringIO()
    err = io.StringIO()
    previous_home = os.environ.get("HOME")
    previous_no_color = os.environ.get("NO_COLOR")
    os.environ["HOME"] = str(home)
    os.environ["NO_COLOR"] = "1"
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = module.main([str(arg) for arg in args])
            except SystemExit as exc:  # argparse exits 2 on a usage error
                code = exc.code if isinstance(exc.code, int) else 0
    finally:
        if previous_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = previous_home
        if previous_no_color is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = previous_no_color
    return int(code or 0), out.getvalue(), err.getvalue()


def check_help(demo: Demo, home: Path) -> None:
    code, out, _ = run_tool(home, "--help")
    demo.check("help exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    for command in ("estimate-goad", "estimate-goat", "log-pair", "schedule", "status"):
        demo.expect_contains(f"help lists {command}", out, command)


def check_estimator(demo: Demo, home: Path) -> None:
    canonical: dict[str, str] = {}
    for verdict, shoulder, span, balance, ratio in ESTIMATE_CASES:
        code, out, _ = run_tool(home, "estimate-goad", "--shoulder", shoulder, "--span", span)
        canonical[verdict] = out
        label = f"estimate-goad {shoulder}/{span}"
        demo.check(f"{label} exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
        demo.expect_contains(f"{label} length 189.0", out, "189.0 cm")
        demo.expect_contains(f"{label} balance point {balance}", out, f"{balance} cm from grip")
        demo.expect_contains(f"{label} grip ratio {ratio}", out, ratio)
        demo.expect_contains(f"{label} verdict {verdict}", out, verdict)
    alias_output = run_tool(home, "estimate-goat", "--shoulder", "140", "--span", "200")[1]
    demo.expect_equal("estimate-goat prints byte-identical output", alias_output, canonical["balanced"])


def check_pair_log(demo: Demo, home: Path) -> None:
    today = dt.date.today().isoformat()

    code, out, _ = run_tool(home, "log-pair", "--pair", "Bess,Duke", "--stamina", "2",
                            "--note", "long pull, muddy")
    demo.check("log-pair with note exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("log-pair echoes entry id 1", out, "entry id  1")
    demo.expect_contains("log-pair echoes today's date", out, today)
    demo.expect_contains("log-pair echoes the note", out, "long pull, muddy")
    demo.expect_contains("log-pair raises the REST flag", out, "REST")

    code, out, _ = run_tool(home, "log-pair", "--pair", "Duke,Bess", "--stamina", "3",
                            "--date", "2024-05-01")
    demo.check("log-pair without note exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("log-pair echoes entry id 2", out, "entry id  2")
    demo.expect_contains("log-pair records the given date", out, "2024-05-01")
    demo.expect_contains("log-pair raises the WATCH flag", out, "WATCH")
    demo.expect_missing("log-pair without --note prints no note line", out, "note")

    code, out, _ = run_tool(home, "log-pair", "--pair", "Fern,Ash", "--stamina", "4")
    demo.check("log-pair stamina 4 exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_missing("log-pair stamina 4 raises no warning", out, "warning")
    demo.expect_contains("log-pair canonicalises the pair name", out, "Ash + Fern")


def check_schedule(demo: Demo, home: Path) -> None:
    code, out, _ = run_tool(home, "schedule", "--yoke", "y1", "--last", "2024-05-01",
                            "--wear", "watch")
    demo.check("schedule record exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("schedule record shows last date", out, "2024-05-01")
    demo.expect_contains("schedule record shows wear grade", out, "watch")
    demo.expect_contains("schedule record shows next due = last + 30 days", out, "2024-05-31")
    demo.expect_contains("schedule record shows the 30-day interval", out, "30 days")

    code, out, _ = run_tool(home, "schedule", "--yoke", "y2", "--last", "2024-05-02",
                            "--wear", "replace")
    demo.check("schedule replace exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("schedule replace next due = last + 7 days", out, "2024-05-09")

    code, out, _ = run_tool(home, "schedule")
    demo.check("schedule listing exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("schedule listing shows y1", out, "y1")
    demo.expect_contains("schedule listing shows y2", out, "y2")
    demo.expect_contains("schedule listing shows the due note", out, "overdue by")
    demo.check("schedule listing sorts by next due date", out.find("y2") < out.find("y1"),
               expected="y2 (next due 2024-05-09) listed before y1 (2024-05-31)",
               actual=one_line(out))

    code, out, err = run_tool(home, "schedule", "--yoke", "y3", "--last", "2024-05-01")
    demo.check("partial schedule flags exit 2", code == 2, expected="exit code 2", actual=f"exit code {code}")
    demo.expect_contains("partial schedule error names --wear", err, "--wear")
    demo.expect_missing("partial schedule call wrote nothing", run_tool(home, "schedule")[1], "y3")


def check_status(demo: Demo, home: Path) -> None:
    today = dt.date.today().isoformat()
    code, out, _ = run_tool(home, "status")
    demo.check("status exits 0", code == 0, expected="exit code 0", actual=f"exit code {code}")
    demo.expect_contains("status shows one canonical pair line", out, "Bess + Duke")
    demo.expect_contains("status shows the latest stamina rating", out, "3/5")
    demo.expect_contains("status shows the latest flag", out, "WATCH")
    demo.expect_contains("status shows the second pair", out, "Ash + Fern")
    demo.expect_contains("status lists the yokes", out, "y1")
    demo.expect_contains("status shows the yoke next due date", out, "2024-05-31")
    demo.check("status shows today's entry date", today in out,
               expected=f"the date {today} in the status output", actual=one_line(out))
    demo.check("status prints exactly one line for the Bess + Duke pair",
               sum(1 for line in out.splitlines() if "Bess + Duke" in line) == 1,
               expected="one pair line for Bess + Duke", actual=one_line(out))


def check_store(demo: Demo, home: Path) -> None:
    store = home / ".goadspark.json"
    demo.check("store file created at $HOME/.goadspark.json", store.exists(),
               expected=f"a file at {store}", actual="missing")
    if not store.exists():
        return
    data = json.loads(store.read_text(encoding="utf-8"))
    demo.check("store carries version 1", data.get("version") == 1,
               expected="version 1", actual=str(data.get("version")))
    demo.check("store kept all three pair-log entries", len(data.get("pair_log", [])) == 3,
               expected="3 pair_log entries", actual=f"{len(data.get('pair_log', []))} entries")
    demo.check("store kept both yoke records", len(data.get("yokes", [])) == 2,
               expected="2 yoke records", actual=f"{len(data.get('yokes', []))} records")


def run_checks(demo: Demo, home: Path) -> None:
    check_help(demo, home)
    check_estimator(demo, home)
    check_pair_log(demo, home)
    check_schedule(demo, home)
    check_status(demo, home)
    check_store(demo, home)


SHOWCASE_USAGE = """usage: demo_goadspark.py [--showcase]

  (no option)  run the isolated end-to-end smoke checks and exit 0 only if all pass
  --showcase   print the real goadspark output for a guided walkthrough in a
               throwaway HOME (exit 0)
  --help       show this message
"""


def showcase_commands(today: dt.date) -> list[tuple[str, ...]]:
    """Commands for the guided walkthrough, dated relative to *today*."""

    def days_ago(days: int) -> str:
        return (today - dt.timedelta(days=days)).isoformat()

    return [
        ("--help",),
        ("estimate-goad", "--shoulder", "140", "--span", "120"),
        ("estimate-goad", "--shoulder", "140", "--span", "200"),
        ("estimate-goat", "--shoulder", "140", "--span", "280"),
        ("log-pair", "--pair", "Bess,Duke", "--stamina", "2", "--note", "long pull, muddy"),
        ("log-pair", "--pair", "Fern,Ash", "--stamina", "4", "--note", "steady, no heat"),
        ("log-pair", "--pair", "Duke,Bess", "--stamina", "3", "--date", days_ago(9)),
        ("schedule", "--yoke", "yoke-north", "--last", days_ago(40), "--wear", "watch"),
        ("schedule", "--yoke", "yoke-south", "--last", days_ago(80), "--wear", "ok"),
        ("schedule", "--yoke", "yoke-old", "--last", days_ago(200), "--wear", "replace"),
        ("schedule",),
        ("status",),
    ]


def showcase() -> int:
    """Print the real tool output for a guided walkthrough in a throwaway HOME."""
    today = dt.date.today()
    temp_home = Path(tempfile.mkdtemp(prefix="goadspark-showcase-"))
    print(f"Goadspark walkthrough — isolated HOME {temp_home}")
    try:
        for args in showcase_commands(today):
            rendered = " ".join(f'"{arg}"' if " " in arg else arg for arg in args)
            print(f"\n$ goadspark {rendered}")
            code, out, err = run_tool(temp_home, *args)
            if out:
                print(out.rstrip("\n"))
            if err:
                print(err.rstrip("\n"))
            print(f"  [exit {code}]")
    finally:
        shutil.rmtree(temp_home, ignore_errors=True)
    print("\nWalkthrough complete — the throwaway HOME has been removed.")
    return 0


def run_smoke_checks() -> int:
    real_home_env = os.environ.get("HOME", "").strip()
    real_home = Path(real_home_env) if real_home_env else Path.home()
    real_store = real_home / ".goadspark.json"
    real_store_existed = real_store.exists()

    demo = Demo()
    temp_home = Path(tempfile.mkdtemp(prefix="goadspark-demo-"))
    try:
        run_checks(demo, temp_home)
    finally:
        shutil.rmtree(temp_home, ignore_errors=True)

    demo.check("temporary HOME removed after the run", not temp_home.exists(),
               expected=f"{temp_home} deleted", actual="still present")
    demo.check("no store written into the real HOME", real_store_existed or not real_store.exists(),
               expected=f"no new {real_store}", actual="a store appeared in the real HOME")

    passed = demo.total - demo.failed
    if demo.failed:
        print(f"\nFAILED: {demo.failed} of {demo.total} checks failed ({passed} passed)")
        return 1
    print(f"\nAll {demo.total} checks passed (ran inside a throwaway HOME, now removed)")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(SHOWCASE_USAGE.rstrip("\n"))
        return 0
    if args and args[0] == "--showcase":
        return showcase()
    if args:
        print(f"error: unknown option {args[0]!r}", file=sys.stderr)
        print(SHOWCASE_USAGE.rstrip("\n"), file=sys.stderr)
        return 2
    return run_smoke_checks()


if __name__ == "__main__":
    sys.exit(main())
