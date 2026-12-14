# Installing Goadspark

Goadspark is a single-file Python command-line tool with no runtime
dependencies. Installing it means: make sure Python 3.9 or newer is present,
optionally register the `goadspark` console script, and optionally install
`pytest` to run the test suite.

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.9+ | `python3 --version`. The standard library is all the tool needs. |
| pip (optional) | Only for the `goadspark` console script and for `pytest`. |
| pytest 8+ (optional) | Only for `python3 -m pytest`. |

Nothing else is required: no compiler, no database server, no system packages,
no network at run time. Goadspark never installs anything system-wide.

## 1. Install the project dependencies

```bash
bash install.sh
```

The script upgrades `pip`/`setuptools`/`wheel` when it can, installs
`requirements.txt` (`pytest`, used only by the test suite), tries to register
the `goadspark` console script, then runs an import self-check of `goadspark.py`
and **exits**. It is safe to re-run and it never starts a server or a daemon.

Goadspark has no seed step: its store is created the first time you write an
entry (see step 4). The scripted demo in step 3 manufactures its own sample
entries inside a throwaway `HOME`, so nothing is planted in your own home.

If you prefer to skip the script entirely, `python3 goadspark.py --help` already
works from a fresh checkout — the tool is pure standard library.

## 2. Verify the install

```bash
python3 -c "import goadspark"      # import self-check
python3 goadspark.py --help        # every subcommand and the alias
python3 -m pytest                  # the test suite (needs pytest)
```

Expected: the `--help` output lists `estimate-goad (estimate-goat)`, `log-pair`,
`schedule` and `status`, and the test suite prints all tests passing.

## 3. Run the end-to-end demo

```bash
bash demo.sh
```

This runs `demo_goadspark.py`, which drives the real command line inside a
temporary `HOME`, prints a `PASS` line per assertion, and then prints a guided
walkthrough of the actual command output. It exits `0` only when every check
passes, and it removes its temporary directory afterwards — no
`.goadspark.json` appears in your real home.

## 4. Use it

```bash
python3 goadspark.py estimate-goad --shoulder 140 --span 200
python3 goadspark.py log-pair --pair "Bess,Duke" --stamina 2 --note "long pull, muddy"
python3 goadspark.py schedule --yoke y1 --last 2024-05-01 --wear watch
python3 goadspark.py status
```

If the console script was registered during step 1, `goadspark` can be used in
place of `python3 goadspark.py`.

The store is `$HOME/.goadspark.json`. Point `HOME` at any directory to keep a
separate store:

```bash
HOME=/tmp/goadspark-demo python3 goadspark.py status
```

## Uninstalling

Delete the files you unpacked and, if you want the data gone as well, delete
`$HOME/.goadspark.json`. If the console script was installed, remove it with
`python3 -m pip uninstall goadspark`.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `error: store is unreadable: ...` (exit 1) | The store file is not valid JSON or has the wrong shape. Inspect or move `$HOME/.goadspark.json` aside; the tool recreates it on the next write. |
| `error: the following arguments are required: --span` (exit 2) | A required option is missing — run the subcommand with `--help`. |
| `command not found: goadspark` | The console script was not registered (no pip, or no permission). Use `python3 goadspark.py` instead. |
| `No module named pytest` | Run `python3 -m pip install -r requirements.txt` — only the test suite needs it. |
