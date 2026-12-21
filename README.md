# Goadspark — complete Full-stack app command-line tool example app

Want to run your own command-line tool without paying for SaaS? **Goadspark** is a free, Apache-2.0-licensed Full-stack app project that you can clone and self-host today. Goadspark is a single-file, standard-library-only Python command-line tool for a draft-ox team: it estimates goad length and balance point from ox shoulder height and yoke span, logs team pairs with per-ox stamina rat…. Every Goadspark feature — every screen, every seed record — is here. [Open Goadspark on cenius.ai](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Goadspark demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Video walkthrough](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp)** — see the app in action on the cenius.ai project page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Goadspark command-line tool screenshot 1"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Every example below is the real output of `python3 goadspark.py` (the console
script `goadspark` is equivalent). Dates in the samples come from one sample
run, so the "overdue by N days" notes move with today's date.

### Draft a goad: `estimate-goad` (alias `estimate-goat`)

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

_Full guide: [`USAGE.md`](USAGE.md)_

## Features

- Draft ox goad length and balance estimator
- Team pair log with stamina flags
- Yoke wear inspection schedule
- Local JSON store with safe atomic writes
- Status overview command
- Subcommand CLI ergonomics and validation

## Architecture

Everything runs out of the box: a Full-stack app codebase (13 files). Dependency management and data seeding are both handled by `./install.sh` — run it once, then start the server. Top-level layout: `tests/`. Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## FAQ

### How do I get Goadspark running locally?

Clone this repository and run `./install.sh`, then start the app as described in [`INSTALL.md`](INSTALL.md). Goadspark is fully self-hostable — no external services are required to try it.

### What license does Goadspark use?

Yes — Apache-2.0-licensed, so commercial use, modification, and distribution are all permitted. Read the full terms in [LICENSE](LICENSE).

### How do I make Goadspark my own brand?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp): the platform handles the changes and grants full rebrand rights on the result.

### Is Goadspark editable without a developer?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

### Which technology stack does Goadspark use?

Goadspark is a Full-stack app application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include draft ox goad length and balance estimator.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Goadspark on the marketplace](https://cenius.ai/marketplace/p/goadspark?ref=gh&utm_campaign=goadspark-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
