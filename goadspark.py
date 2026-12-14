#!/usr/bin/env python3
"""Goadspark — draft ox goad estimator, team pair log and yoke wear schedule.

A single-file, standard-library-only command-line tool for a working-ox team:

  estimate-goad (alias estimate-goat)  draft a goad length and balance verdict
  log-pair                             append a pair stamina entry + warning flag
  schedule                             record a yoke inspection or list the schedule
  status                               one-screen summary over the local store

All persistence goes through one JSON file: $HOME/.goadspark.json (HOME is
honoured explicitly, so HOME=<tempdir> isolates a run on POSIX and Windows).

Exit codes: 0 success, 2 usage/validation error, 1 data/store error.
Results go to stdout, one-line errors to stderr, never a Python traceback.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

PROG = "goadspark"
STORE_FILENAME = ".goadspark.json"
STORE_VERSION = 1

# --- estimator constants ---------------------------------------------------
GOAD_LENGTH_FACTOR = 1.35
SHOULDER_RANGE_CM = (100.0, 190.0)
SPAN_RANGE_CM = (100.0, 300.0)
BALANCE_BAND = (0.38, 0.46)

# --- derived-value tables (D6: one table, shared by log-pair/schedule/status) --
STAMINA_RANGE = (1, 5)
STAMINA_FLAGS: dict[int, str] = {1: "REST", 2: "REST", 3: "WATCH", 4: "", 5: ""}
FLAG_ADVICE: dict[str, str] = {
    "REST": "rest this pair before the next pull",
    "WATCH": "light work only, re-check stamina tomorrow",
}
WEAR_INTERVAL_DAYS: dict[str, int] = {"ok": 90, "watch": 30, "replace": 7}
WEAR_GRADES = tuple(WEAR_INTERVAL_DAYS)  # declaration order: ok, watch, replace

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# --- terminal presentation (calm-precise: one accent, no colour-only signal) --
ACCENT_SEQ = "\x1b[38;2;0;140;161m"  # oklch(0.58 0.12 210) == #008ca1
DIM_SEQ = "\x1b[2m"
RESET_SEQ = "\x1b[0m"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

VERDICT_ADVICE = {
    "tip-heavy": "balance point sits close to the grip, the tip carries the weight",
    "balanced": "balance point sits inside the 0.38-0.46 grip band",
    "handle-heavy": "balance point sits far from the grip, the handle carries the weight",
}


class StoreError(Exception):
    """Raised when the local store cannot be read, understood or written."""


# ---------------------------------------------------------------------------
# presentation helpers
# ---------------------------------------------------------------------------
def color_enabled(stream: Any) -> bool:
    """True only for an interactive terminal that has not opted out of colour."""
    if os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


def paint(text: str, seq: str) -> str:
    """Wrap *text* in an ANSI sequence when stdout is a colour-capable terminal."""
    if not text or not color_enabled(sys.stdout):
        return text
    return f"{seq}{text}{RESET_SEQ}"


def visible_len(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - visible_len(text))


def format_table(rows: Sequence[Sequence[str]], indent: str = "  ", gap: str = "  ",
                 header: bool = False) -> list[str]:
    """Render *rows* as aligned plain-text columns, optionally under a rule."""
    if not rows:
        return []
    columns = len(rows[0])
    widths = [max(visible_len(row[i]) for row in rows) for i in range(columns)]
    lines: list[str] = []
    for index, row in enumerate(rows):
        cells = [pad(row[i], widths[i]) for i in range(columns)]
        lines.append((indent + gap.join(cells)).rstrip())
        if header and index == 0:
            rule = [paint("─" * widths[i], DIM_SEQ) for i in range(columns)]
            lines.append((indent + gap.join(rule)).rstrip())
    return lines


def heading(title: str) -> list[str]:
    text = f"{PROG} {title}"
    return [text, paint("─" * len(text), DIM_SEQ)]


# ---------------------------------------------------------------------------
# store model
# ---------------------------------------------------------------------------
def canonical_pair_key(ox_a: str, ox_b: str) -> tuple[str, str]:
    """Order-independent key for a pair of oxen."""
    first, second = sorted((ox_a.casefold(), ox_b.casefold()))
    return (first, second)


def canonical_pair_label(ox_a: str, ox_b: str) -> str:
    """Display name for a pair, alphabetically ordered: 'Bess + Duke'."""
    ordered = sorted((ox_a, ox_b), key=lambda name: name.casefold())
    return " + ".join(ordered)


@dataclass(frozen=True)
class PairLogEntry:
    id: int
    ox_a: str
    ox_b: str
    date: str
    stamina: int
    flag: str
    note: str

    @property
    def pair_label(self) -> str:
        return canonical_pair_label(self.ox_a, self.ox_b)

    @property
    def pair_key(self) -> tuple[str, str]:
        return canonical_pair_key(self.ox_a, self.ox_b)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "ox_a": self.ox_a,
            "ox_b": self.ox_b,
            "date": self.date,
            "stamina": self.stamina,
            "flag": self.flag,
            "note": self.note,
        }


@dataclass(frozen=True)
class YokeWearRecord:
    yoke_id: str
    last: str
    wear: str
    next_due: str

    def to_json(self) -> dict[str, Any]:
        return {
            "yoke_id": self.yoke_id,
            "last": self.last,
            "wear": self.wear,
            "next_due": self.next_due,
        }


@dataclass
class Store:
    path: Path
    pair_log: list[PairLogEntry] = field(default_factory=list)
    yokes: list[YokeWearRecord] = field(default_factory=list)

    def next_entry_id(self) -> int:
        return max((entry.id for entry in self.pair_log), default=0) + 1

    def to_json(self) -> dict[str, Any]:
        return {
            "version": STORE_VERSION,
            "pair_log": [entry.to_json() for entry in self.pair_log],
            "yokes": [yoke.to_json() for yoke in self.yokes],
        }


def resolve_store_path() -> Path:
    """$HOME/.goadspark.json, honouring an explicit HOME on POSIX and Windows."""
    home_env = os.environ.get("HOME", "").strip()
    base = Path(home_env) if home_env else Path.home()
    return base / STORE_FILENAME


# ---------------------------------------------------------------------------
# derived values
# ---------------------------------------------------------------------------
def derive_stamina_flag(stamina: int) -> str:
    return STAMINA_FLAGS[stamina]


def derive_next_due(last: dt.date, wear: str) -> dt.date:
    return last + dt.timedelta(days=WEAR_INTERVAL_DAYS[wear])


def due_note(next_due: dt.date, today: dt.date) -> str:
    """Humanised overdue / due-in note shared by schedule and status."""
    delta = (next_due - today).days
    if delta < 0:
        days = -delta
        return f"overdue by {days} day{'' if days == 1 else 's'}"
    if delta == 0:
        return "due today"
    return f"due in {delta} day{'' if delta == 1 else 's'}"


@dataclass(frozen=True)
class GoadEstimate:
    shoulder_cm: float
    span_cm: float
    length_cm: float
    balance_from_grip_cm: float
    grip_ratio: float
    verdict: str


def balance_verdict(grip_ratio: float) -> str:
    low, high = BALANCE_BAND
    if grip_ratio < low:
        return "tip-heavy"
    if grip_ratio > high:
        return "handle-heavy"
    return "balanced"


def estimate_goad(shoulder_cm: float, span_cm: float) -> GoadEstimate:
    """Length, input-dependent balance point, grip ratio and balance verdict."""
    length_cm = round(GOAD_LENGTH_FACTOR * shoulder_cm, 1)
    balance_cm = round(length_cm * shoulder_cm / (shoulder_cm + span_cm), 1)
    grip_ratio = round(balance_cm / length_cm, 2) if length_cm else 0.0
    return GoadEstimate(
        shoulder_cm=shoulder_cm,
        span_cm=span_cm,
        length_cm=length_cm,
        balance_from_grip_cm=balance_cm,
        grip_ratio=grip_ratio,
        verdict=balance_verdict(grip_ratio),
    )


# ---------------------------------------------------------------------------
# store IO
# ---------------------------------------------------------------------------
def type_label(value: Any) -> str:
    return type(value).__name__


def is_iso_date(text: str) -> bool:
    if not ISO_DATE_RE.match(text):
        return False
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def parse_entry(raw: Any, index: int, path: Path) -> PairLogEntry:
    where = f"store is unreadable: {path}: pair_log[{index}]"
    if not isinstance(raw, dict):
        raise StoreError(f"{where} must be an object, found {type_label(raw)}")
    for key in ("id", "ox_a", "ox_b", "date", "stamina", "flag", "note"):
        if key not in raw:
            raise StoreError(f"{where} is missing the {key} field")
    entry_id = raw["id"]
    if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id < 1:
        raise StoreError(f"{where} has an invalid id")
    for key in ("ox_a", "ox_b"):
        if not isinstance(raw[key], str) or not raw[key].strip():
            raise StoreError(f"{where} has an invalid {key}")
    date_raw = raw["date"]
    if not isinstance(date_raw, str) or not is_iso_date(date_raw):
        raise StoreError(f"{where} has an invalid date (expected YYYY-MM-DD)")
    stamina = raw["stamina"]
    if (
        not isinstance(stamina, int)
        or isinstance(stamina, bool)
        or not STAMINA_RANGE[0] <= stamina <= STAMINA_RANGE[1]
    ):
        raise StoreError(f"{where} has an invalid stamina (allowed 1-5)")
    if not isinstance(raw["flag"], str):
        raise StoreError(f"{where} has an invalid flag")
    if not isinstance(raw["note"], str):
        raise StoreError(f"{where} has an invalid note")
    return PairLogEntry(
        id=entry_id,
        ox_a=raw["ox_a"],
        ox_b=raw["ox_b"],
        date=date_raw,
        stamina=stamina,
        flag=raw["flag"],
        note=raw["note"],
    )


def parse_yoke(raw: Any, index: int, path: Path) -> YokeWearRecord:
    where = f"store is unreadable: {path}: yokes[{index}]"
    if not isinstance(raw, dict):
        raise StoreError(f"{where} must be an object, found {type_label(raw)}")
    for key in ("yoke_id", "last", "wear", "next_due"):
        if key not in raw:
            raise StoreError(f"{where} is missing the {key} field")
    if not isinstance(raw["yoke_id"], str) or not raw["yoke_id"].strip():
        raise StoreError(f"{where} has an invalid yoke_id")
    for key in ("last", "next_due"):
        if not isinstance(raw[key], str) or not is_iso_date(raw[key]):
            raise StoreError(f"{where} has an invalid {key} date (expected YYYY-MM-DD)")
    wear = raw["wear"]
    if not isinstance(wear, str) or wear not in WEAR_INTERVAL_DAYS:
        allowed = ", ".join(WEAR_GRADES)
        raise StoreError(f"{where} has an invalid wear grade (allowed {allowed})")
    return YokeWearRecord(
        yoke_id=raw["yoke_id"],
        last=raw["last"],
        wear=wear,
        next_due=raw["next_due"],
    )


def load_store(path: Path) -> Store:
    """Load and validate the whole store; never writes, never partially reads."""
    if not path.exists():
        return Store(path=path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StoreError(f"store is unreadable: {path} ({exc.strerror or exc})") from exc
    except UnicodeDecodeError as exc:
        raise StoreError(f"store is unreadable: {path} is not valid UTF-8") from exc
    try:
        data = json.loads(raw_text)
    except ValueError as exc:
        raise StoreError(f"store is unreadable: {path} does not hold valid JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise StoreError(
            f"store is unreadable: {path} must hold a JSON object, found {type_label(data)}"
        )
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise StoreError(f"store is unreadable: {path}: version must be an integer")
    if version != STORE_VERSION:
        raise StoreError(
            f"store is unreadable: {path}: unsupported store version {version} "
            f"(this build reads version {STORE_VERSION})"
        )
    pair_log_raw = data.get("pair_log")
    if not isinstance(pair_log_raw, list):
        raise StoreError(f"store is unreadable: {path}: pair_log must be a list")
    yokes_raw = data.get("yokes")
    if not isinstance(yokes_raw, list):
        raise StoreError(f"store is unreadable: {path}: yokes must be a list")
    return Store(
        path=path,
        pair_log=[parse_entry(raw, i, path) for i, raw in enumerate(pair_log_raw)],
        yokes=[parse_yoke(raw, i, path) for i, raw in enumerate(yokes_raw)],
    )


def save_store(store: Store) -> None:
    """Write the store, creating the parent directory on the first write."""
    payload = json.dumps(store.to_json(), indent=2, ensure_ascii=False) + "\n"
    try:
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text(payload, encoding="utf-8")
    except OSError as exc:
        raise StoreError(
            f"store could not be written: {store.path} ({exc.strerror or exc})"
        ) from exc


# ---------------------------------------------------------------------------
# option validation
# ---------------------------------------------------------------------------
def number_text(value: float) -> str:
    return f"{value:g}"


def validate_range(parser: argparse.ArgumentParser, option: str, value: float,
                   low: float, high: float) -> None:
    if not (low <= value <= high):
        parser.error(
            f"argument {option}: {number_text(value)} is out of range "
            f"(allowed {number_text(low)}-{number_text(high)})"
        )


def parse_date_option(parser: argparse.ArgumentParser, option: str, raw: str | None,
                      default: dt.date | None) -> dt.date:
    if raw is None:
        if default is None:
            parser.error(f"argument {option}: a date is required (expected YYYY-MM-DD)")
        return default
    if not is_iso_date(raw):
        parser.error(f"argument {option}: {raw!r} is not a valid ISO date (expected YYYY-MM-DD)")
    return dt.date.fromisoformat(raw)


def parse_pair(parser: argparse.ArgumentParser, raw: str) -> tuple[str, str]:
    names = [part.strip() for part in raw.split(",")]
    if len(names) != 2 or not all(names):
        parser.error(
            "argument --pair: expected two ox names separated by a comma, "
            f'e.g. "Bess,Duke" (got {raw!r})'
        )
    if names[0].casefold() == names[1].casefold():
        parser.error(f"argument --pair: the two oxen must be different (got {raw!r})")
    return names[0], names[1]


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def cmd_estimate(args: argparse.Namespace) -> int:
    parser: argparse.ArgumentParser = args.parser
    load_store(resolve_store_path())  # every command validates the store first (F4)
    validate_range(parser, "--shoulder", args.shoulder, *SHOULDER_RANGE_CM)
    validate_range(parser, "--span", args.span, *SPAN_RANGE_CM)
    estimate = estimate_goad(args.shoulder, args.span)
    rows = [
        ["shoulder height", f"{number_text(estimate.shoulder_cm)} cm"],
        ["team span", f"{number_text(estimate.span_cm)} cm"],
        ["recommended length", f"{estimate.length_cm:.1f} cm"],
        ["balance point", f"{estimate.balance_from_grip_cm:.1f} cm from grip"],
        ["grip ratio", f"{estimate.grip_ratio:.2f}"],
        ["verdict", paint(estimate.verdict, ACCENT_SEQ)],
        ["note", VERDICT_ADVICE[estimate.verdict]],
    ]
    print("\n".join(heading("estimate-goad") + format_table(rows)))
    return 0


def cmd_log_pair(args: argparse.Namespace) -> int:
    parser: argparse.ArgumentParser = args.parser
    store = load_store(resolve_store_path())
    ox_a, ox_b = parse_pair(parser, args.pair)
    low, high = STAMINA_RANGE
    if not low <= args.stamina <= high:
        parser.error(f"argument --stamina: {args.stamina} is out of range (allowed {low}-{high})")
    entry_date = parse_date_option(parser, "--date", args.date, dt.date.today())
    note = (args.note or "").strip()
    entry = PairLogEntry(
        id=store.next_entry_id(),
        ox_a=ox_a,
        ox_b=ox_b,
        date=entry_date.isoformat(),
        stamina=args.stamina,
        flag=derive_stamina_flag(args.stamina),
        note=note,
    )
    store.pair_log.append(entry)
    save_store(store)

    rows = [
        ["entry id", str(entry.id)],
        ["pair", entry.pair_label],
        ["date", entry.date],
        ["stamina", f"{entry.stamina}/5"],
    ]
    if entry.flag:
        warning = f"{entry.flag} — {FLAG_ADVICE[entry.flag]}"
        rows.append(["warning", paint(warning, ACCENT_SEQ)])
    if entry.note:
        rows.append(["note", entry.note])
    print("\n".join(heading("log-pair") + format_table(rows)))
    return 0


def print_schedule_listing(store: Store) -> int:
    today = dt.date.today()
    lines = heading("schedule")
    if not store.yokes:
        lines.append("  no yokes recorded yet")
        lines.append(
            "  record one with: goadspark schedule --yoke y1 --last YYYY-MM-DD --wear ok|watch|replace"
        )
        print("\n".join(lines))
        return 0
    ordered = sorted(store.yokes, key=lambda yoke: (yoke.next_due, yoke.yoke_id))
    rows = [["yoke", "wear", "last", "next due", "status"]]
    for yoke in ordered:
        status = due_note(dt.date.fromisoformat(yoke.next_due), today)
        if status.startswith("overdue") or status == "due today":
            status = paint(status, ACCENT_SEQ)
        rows.append([yoke.yoke_id, yoke.wear, yoke.last, yoke.next_due, status])
    lines.extend(format_table(rows, header=True))
    print("\n".join(lines))
    return 0


def cmd_schedule(args: argparse.Namespace) -> int:
    parser: argparse.ArgumentParser = args.parser
    store = load_store(resolve_store_path())
    supplied = {
        option: value
        for option, value in (("--yoke", args.yoke), ("--last", args.last), ("--wear", args.wear))
        if value is not None
    }
    if not supplied:
        return print_schedule_listing(store)
    missing = [option for option in ("--yoke", "--last", "--wear") if option not in supplied]
    if missing:
        parser.error(
            f"missing required option(s): {', '.join(missing)} "
            "(record a yoke with --yoke, --last and --wear together)"
        )
    yoke_id = args.yoke.strip()
    if not yoke_id:
        parser.error("argument --yoke: yoke id must not be empty")
    last_date = parse_date_option(parser, "--last", args.last, None)
    wear = args.wear
    next_due = derive_next_due(last_date, wear)
    record = YokeWearRecord(
        yoke_id=yoke_id,
        last=last_date.isoformat(),
        wear=wear,
        next_due=next_due.isoformat(),
    )
    # upsert: exactly one record per yoke id, never a duplicate row
    store.yokes = [yoke for yoke in store.yokes if yoke.yoke_id != yoke_id]
    store.yokes.append(record)
    save_store(store)

    today = dt.date.today()
    rows = [
        ["yoke id", record.yoke_id],
        ["last inspected", record.last],
        ["wear grade", paint(record.wear, ACCENT_SEQ)],
        ["interval", f"{WEAR_INTERVAL_DAYS[wear]} days"],
        ["next due", record.next_due],
        ["status", due_note(next_due, today)],
    ]
    print("\n".join(heading("schedule") + format_table(rows)))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    store = load_store(resolve_store_path())
    today = dt.date.today()
    lines = heading("status")
    lines.append(f"  store  {store.path}")

    latest: dict[tuple[str, str], PairLogEntry] = {}
    for entry in sorted(store.pair_log, key=lambda item: item.id):
        latest[entry.pair_key] = entry
    pairs = sorted(latest.values(), key=lambda item: item.pair_label.casefold())

    lines.append("")
    lines.append(f"  pairs ({len(pairs)})")
    if not pairs:
        lines.append("    no pairs logged yet")
        lines.append('    log one with: goadspark log-pair --pair "Bess,Duke" --stamina 3')
    else:
        rows = [["pair", "stamina", "flag", "last logged"]]
        for entry in pairs:
            rows.append([entry.pair_label, f"{entry.stamina}/5", entry.flag or "none", entry.date])
        lines.extend(format_table(rows, indent="    ", header=True))

    yokes = sorted(store.yokes, key=lambda yoke: (yoke.next_due, yoke.yoke_id))
    lines.append("")
    lines.append(f"  yokes ({len(yokes)})")
    if not yokes:
        lines.append("    no yokes recorded yet")
        lines.append(
            "    record one with: goadspark schedule --yoke y1 --last YYYY-MM-DD "
            "--wear ok|watch|replace"
        )
    else:
        rows = [["yoke", "wear", "last", "next due", "status"]]
        for yoke in yokes:
            rows.append([
                yoke.yoke_id,
                yoke.wear,
                yoke.last,
                yoke.next_due,
                due_note(dt.date.fromisoformat(yoke.next_due), today),
            ])
        lines.extend(format_table(rows, indent="    ", header=True))

    print("\n".join(lines))
    return 0


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------
ROOT_EPILOG = """
examples:
  goadspark estimate-goad --shoulder 140 --span 200
  goadspark estimate-goat --shoulder 140 --span 120
  goadspark log-pair --pair "Bess,Duke" --stamina 2 --note "long pull, muddy"
  goadspark schedule --yoke y1 --last 2024-05-01 --wear watch
  goadspark schedule
  goadspark status

store: $HOME/.goadspark.json (set HOME to isolate a run)
exit codes: 0 success, 2 usage/validation error, 1 data/store error
"""

ESTIMATE_EPILOG = """
examples:
  goadspark estimate-goad --shoulder 140 --span 120   # handle-heavy
  goadspark estimate-goad --shoulder 140 --span 200   # balanced
  goadspark estimate-goad --shoulder 140 --span 280   # tip-heavy

`estimate-goat` is an alias of this command and prints identical output.
"""

LOG_PAIR_EPILOG = """
examples:
  goadspark log-pair --pair "Bess,Duke" --stamina 2
  goadspark log-pair --pair "Bess,Duke" --stamina 3 --date 2024-05-01
  goadspark log-pair --pair "Fern,Ash" --stamina 4 --note "steady, no heat"

stamina flags: 1-2 REST, 3 WATCH, 4-5 no warning
the log is append-only; `goadspark status` shows each pair's latest entry
"""

SCHEDULE_EPILOG = """
examples:
  goadspark schedule --yoke y1 --last 2024-05-01 --wear watch   # record or update
  goadspark schedule                                            # list the schedule

wear intervals: ok 90 days, watch 30 days, replace 7 days
recording a yoke that already exists replaces its record
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Goadspark: ox goad length and balance estimator, team pair log "
                    "with stamina flags, and yoke wear inspection schedule.",
        epilog=ROOT_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subcommands = parser.add_subparsers(dest="command", metavar="<command>", required=True)

    estimator = subcommands.add_parser(
        "estimate-goad",
        aliases=["estimate-goat"],
        help="draft a goad length and balance verdict (alias: estimate-goat)",
        description="Estimate a draft goad length, balance point and balance verdict "
                    "from the ox shoulder height and the team span.",
        epilog=ESTIMATE_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    estimator.add_argument("--shoulder", type=float, required=True, metavar="CM",
                           help="ox shoulder height in cm (allowed 100-190)")
    estimator.add_argument("--span", type=float, required=True, metavar="CM",
                           help="team span in cm (allowed 100-300)")
    estimator.set_defaults(handler=cmd_estimate, parser=estimator)

    pair_log = subcommands.add_parser(
        "log-pair",
        help="append a team pair stamina entry and derive its warning flag",
        description="Append one working pair and its stamina rating to the pair log "
                    "and print exactly what was stored.",
        epilog=LOG_PAIR_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    pair_log.add_argument("--pair", required=True, metavar="OX_A,OX_B",
                          help='the two oxen, comma separated, e.g. "Bess,Duke"')
    pair_log.add_argument("--stamina", required=True, type=int, metavar="1-5",
                          help="stamina rating: 1 (spent) to 5 (fresh)")
    pair_log.add_argument("--date", default=None, metavar="YYYY-MM-DD",
                          help="work date (default: today)")
    pair_log.add_argument("--note", default=None, metavar="TEXT",
                          help="free-text note to store with the entry")
    pair_log.set_defaults(handler=cmd_log_pair, parser=pair_log)

    schedule = subcommands.add_parser(
        "schedule",
        help="record a yoke inspection (--yoke/--last/--wear) or list the schedule",
        description="Record or update a yoke's last inspection and wear grade, or list "
                    "every yoke sorted by next-due date when no option is given.",
        epilog=SCHEDULE_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    schedule.add_argument("--yoke", default=None, metavar="ID",
                          help="yoke identifier, e.g. y1")
    schedule.add_argument("--last", default=None, metavar="YYYY-MM-DD",
                          help="date of the last inspection")
    schedule.add_argument("--wear", default=None, choices=list(WEAR_GRADES), metavar="GRADE",
                          help="wear grade: ok (90 days), watch (30 days), replace (7 days)")
    schedule.set_defaults(handler=cmd_schedule, parser=schedule)

    status = subcommands.add_parser(
        "status",
        help="print the latest stamina/flag per pair plus every yoke's next due date",
        description="One plain-text screen over the store: each logged pair's latest "
                    "stamina, flag and date, then each yoke's wear grade and next due date.",
    )
    status.set_defaults(handler=cmd_status, parser=status)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except StoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:  # downstream closed the pipe, e.g. `goadspark status | head`
        try:
            sys.stdout.close()
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
