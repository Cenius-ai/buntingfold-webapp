# BuntingFold — complete Full-stack app command-line tool example app

A Full-stack app command-line tool, open-source and ready to self-host: that's **BuntingFold**. BuntingFold is a local, single-file Python CLI that calculates flag-bunting layouts, estimates fabric yardage, and generates a numbered grommet-placement checklist using only the standard library. BuntingFold ships complete — source, design assets, seed data — under the Apache-2.0 license; no cloud account needed. [Remix BuntingFold on cenius.ai](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp) for a custom build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![BuntingFold demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Watch the full demo video](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp)** — the complete walkthrough, playing on the project's cenius.ai page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="BuntingFold command-line tool screenshot 1"/>

## Architecture

No external services required: the entire command-line tool runs from this Full-stack app repo (21 files). Top-level layout: `tests/`. Run `./install.sh` once to install packages and populate demo data — the app is ready to use immediately after. For environment-specific setup, see [`INSTALL.md`](INSTALL.md).

## Features

- Bunting length calculator
- Fabric yardage estimate
- Grommet placement checklist
- Measurement parsing and formatting
- CLI help and validation

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Three calculators, one file. Every command prints a labelled report; add
`--json` for the same numbers as machine-readable data.

```
buntingfold <command> [options]
  length     flag count + tape cut for a span
  fabric     cut area + linear yardage for a set of flags
  grommets   evenly spaced grommet positions + numbered checklist
  help       usage, units, examples
```

### Units

| Suffix | Meaning |
| --- | --- |
| `in` | inches (canonical internal unit) |
| `ft` (`foot`, `feet`) | feet = 12 in |
| `yd` (`yard`, `yards`) | yards = 36 in |
| `cm` | centimetres = 1/2.54 in |
| `m` (`metre`, `meter`) | metres = 100 cm |

- Inputs accept any suffix in any combination: `12ft 6in`, `12.5ft`, `2yd 3in`,
  `150cm`, `3m`, `0.5in`.
- A number without a unit is rejected — the error names the token.
- `--metric` changes **display** only; inputs stay accepted in either system.
- Metric display shows centimetres below 100 cm and metres at or above it
  (`150cm` → `1.50 m`).
- Money-free, exact math: every length is an exact fraction of an inch and is
  rounded (half-up) only when printed.

### `length` — how many flags, how much tape

Options (all measurements):

| Option | Required | Meaning |
| --- | --- | --- |
| `--span` | yes | finished span, end to end |
| `--flag-width` | yes | width of one flag |
| `--gap` | yes | space between flags (`0in` for touching flags) |
| `--end-allowance` | no (default `0in`) | extra tape at **each** end for tying off |

```bash
python3 buntingfold.py length --span 12ft --flag-width 8in --gap 4in --end-allowance 6in
```

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I self-host BuntingFold?

Everything you need ships in this repo: clone it, run `./install.sh` to install dependencies and seed demo data, then follow [`INSTALL.md`](INSTALL.md) to start it. No external services required.

### What powers BuntingFold under the hood?

BuntingFold is a Full-stack app application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include measurement parsing and formatting.

### Is white-labeling BuntingFold allowed?

Yes. You can edit the source directly under the MIT license, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp) — the platform route grants full rebrand and relicense rights over your derivative.

### Is it OK to ship BuntingFold as part of a product?

Yes — it ships under the Apache-2.0 license, which permits commercial use, modification and redistribution. The full text is in [LICENSE](LICENSE).

### How can I customize BuntingFold without editing code?

Describe what you want changed on [cenius.ai](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp) — no code editing needed; the platform produces a fresh build you can download and deploy.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix BuntingFold on the marketplace](https://cenius.ai/marketplace/p/buntingfold?ref=gh&utm_campaign=buntingfold-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
