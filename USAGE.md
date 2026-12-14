# Using Goadspark

Every example below is the real output of `python3 goadspark.py` (the console
script `goadspark` is equivalent). Dates in the samples come from one sample
run, so the "overdue by N days" notes move with today's date.

## Draft a goad: `estimate-goad` (alias `estimate-goat`)

Give the ox's shoulder height (100-190 cm) and the team span (100-300 cm). The
estimator prints the recommended length, the balance point measured from the
grip, the grip ratio and a verdict for that ratio.

```
$ goadspark estimate-goad --shoulder 140 --span 200
goadspark estimate-goad
───────────────────────
  shoulder height     140 cm
  team span           200 cm
  recommended length  189.0 cm
  balance point       77.8 cm from grip
  grip ratio          0.41
  verdict             balanced
  note                balance point sits inside the 0.38-0.46 grip band
```

The same shoulder with a narrower or a wider pair moves the balance point, so
all three verdicts are reachable from ordinary measurements:

```
$ goadspark estimate-goad --shoulder 140 --span 120
  recommended length  189.0 cm
  balance point       101.8 cm from grip
  grip ratio          0.54
  verdict             handle-heavy

$ goadspark estimate-goad --shoulder 140 --span 280
  recommended length  189.0 cm
  balance point       63.0 cm from grip
  grip ratio          0.33
  verdict             tip-heavy
```

`estimate-goat` is an argparse alias of the same subparser: same flags, same
handler, byte-identical output.

```
$ goadspark estimate-goat --shoulder 140 --span 280
goadspark estimate-goad
...
  grip ratio          0.33
  verdict             tip-heavy
```

Out-of-range or missing values are usage errors, exit code 2, naming the option:

```
$ goadspark estimate-goad --shoulder 90 --span 200
goadspark estimate-goad: error: argument --shoulder: 90 is out of range (allowed 100-190)

$ goadspark estimate-goad --shoulder 140 --span 400
goadspark estimate-goad: error: argument --span: 400 is out of range (allowed 100-300)
```

The estimator is stateless: it never writes to the store.

## Log a pair: `log-pair`

`--pair` takes two distinct ox names separated by a comma, `--stamina` is 1-5,
`--date` defaults to today and `--note` is optional. The confirmation echoes
exactly what was stored.

```
$ goadspark log-pair --pair "Bess,Duke" --stamina 2 --note "long pull, muddy"
goadspark log-pair
──────────────────
  entry id  1
  pair      Bess + Duke
  date      2026-12-14
  stamina   2/5
  warning   REST — rest this pair before the next pull
  note      long pull, muddy
```

Stamina 1-2 raises `REST`, stamina 3 raises `WATCH`, stamina 4-5 raises no
warning at all — and when no `--note` was supplied, no note line is printed:

```
$ goadspark log-pair --pair "Fern,Ash" --stamina 3 --date 2024-05-01
goadspark log-pair
──────────────────
  entry id  2
  pair      Ash + Fern
  date      2024-05-01
  stamina   3/5
  warning   WATCH — light work only, re-check stamina tomorrow
```

The pair is stored in the order you typed it and displayed in one canonical
order, so `Bess,Duke` and `Duke,Bess` are the same pair. The log is append-only:
entries are never edited or deleted, and `status` shows each pair's latest one.

Rejected input exits 2 and leaves the store byte-identical:

```
$ goadspark log-pair --pair "Bess,Bess" --stamina 3
goadspark log-pair: error: argument --pair: the two oxen must be different (got 'Bess,Bess')

$ goadspark log-pair --pair "Bess" --stamina 3
goadspark log-pair: error: argument --pair: expected two ox names separated by a comma, e.g. "Bess,Duke" (got 'Bess')

$ goadspark log-pair --pair "Bess,Duke" --stamina 6
goadspark log-pair: error: argument --stamina: 6 is out of range (allowed 1-5)

$ goadspark log-pair --pair "Bess,Duke" --stamina 3 --date 2024-13-40
goadspark log-pair: error: argument --date: '2024-13-40' is not a valid ISO date (expected YYYY-MM-DD)
```

## Yoke wear inspections: `schedule`

With `--yoke`, `--last` and `--wear` all supplied, `schedule` records (or
updates) one yoke. `next due` is the last inspection plus the interval for that
wear grade: `ok` 90 days, `watch` 30 days, `replace` 7 days.

```
$ goadspark schedule --yoke y1 --last 2024-05-01 --wear watch
goadspark schedule
──────────────────
  yoke id         y1
  last inspected  2024-05-01
  wear grade      watch
  interval        30 days
  next due        2024-05-31
  status          overdue by 927 days
```

Re-recording an existing yoke replaces its record — there is never a duplicate:

```
$ goadspark schedule --yoke y1 --last 2024-06-01 --wear ok
  last inspected  2024-06-01
  wear grade      ok
  interval        90 days
  next due        2024-08-30
```

With no options at all, `schedule` lists every yoke sorted by next-due date:

```
$ goadspark schedule
goadspark schedule
──────────────────
  yoke  wear   last        next due    status
  ────  ─────  ──────────  ──────────  ───────────────────
  y1    watch  2024-05-01  2024-05-31  overdue by 927 days
  y2    ok     2024-06-01  2024-08-30  overdue by 836 days
```

A zero-row schedule says so and names the command that fills it:

```
$ goadspark schedule
goadspark schedule
──────────────────
  no yokes recorded yet
  record one with: goadspark schedule --yoke y1 --last YYYY-MM-DD --wear ok|watch|replace
```

Any partial option set is a usage error naming every missing flag, exits 2 and
changes nothing:

```
$ goadspark schedule --yoke y3 --last 2024-05-01
goadspark schedule: error: missing required option(s): --wear (record a yoke with --yoke, --last and --wear together)

$ goadspark schedule --yoke y3
goadspark schedule: error: missing required option(s): --last, --wear (record a yoke with --yoke, --last and --wear together)

$ goadspark schedule --wear ok
goadspark schedule: error: missing required option(s): --yoke, --last (record a yoke with --yoke, --last and --wear together)
```

## One-screen summary: `status`

`status` shows each pair's most recent entry (alphabetically by pair name) and
every yoke by next-due date:

```
$ goadspark status
goadspark status
────────────────
  store  /home/you/.goadspark.json

  pairs (2)
    pair         stamina  flag   last logged
    ───────────  ───────  ─────  ───────────
    Ash + Fern   3/5      WATCH  2024-05-01
    Bess + Duke  2/5      REST   2026-12-14

  yokes (2)
    yoke  wear   last        next due    status
    ────  ─────  ──────────  ──────────  ───────────────────
    y1    watch  2024-05-01  2024-05-31  overdue by 927 days
    y2    ok     2024-06-01  2024-08-30  overdue by 836 days
```

On an empty store it still exits 0 and tells you what to run:

```
$ goadspark status
goadspark status
────────────────
  store  /home/you/.goadspark.json

  pairs (0)
    no pairs logged yet
    log one with: goadspark log-pair --pair "Bess,Duke" --stamina 3

  yokes (0)
    no yokes recorded yet
    record one with: goadspark schedule --yoke y1 --last YYYY-MM-DD --wear ok|watch|replace
```

## Isolating a run

The store path is resolved from `HOME` when it is set, so a temporary `HOME`
gives you a clean, disposable store:

```
$ HOME=$(mktemp -d) python3 goadspark.py status
```

## Store errors

A store that is not valid JSON, or whose shape is wrong, produces one error line
and exit code 1 — and the file is left exactly as it was:

```
$ goadspark status
error: store is unreadable: /home/you/.goadspark.json does not hold valid JSON (Expecting value: line 1 column 1 (char 0))

$ goadspark status
error: store is unreadable: /home/you/.goadspark.json: pair_log must be a list
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success (including an empty `status` or `schedule` listing) |
| `2` | Usage or validation error: unknown subcommand, missing or partial flags, out-of-range value, unparseable date, invalid pair |
| `1` | Data/store error: the store is unreadable, invalid or unwritable |
