# Using BuntingFold

Three calculators, one file. Every command prints a labelled report; add
`--json` for the same numbers as machine-readable data.

```
buntingfold <command> [options]
  length     flag count + tape cut for a span
  fabric     cut area + linear yardage for a set of flags
  grommets   evenly spaced grommet positions + numbered checklist
  help       usage, units, examples
```

## Units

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

## `length` — how many flags, how much tape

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

```
  flags             12
  occupied span     140 in (11 ft 8 in)
  slack             4 in
  tape cut          152 in (12 ft 8 in)
```

How the numbers are produced (the report prints these lines too):

```
flags    = floor((span + gap) / (flag width + gap))  = floor(148 / 12) = 12
occupied = flags x flag width + (flags - 1) x gap    = 12 x 8 + 11 x 4  = 140 in
tape cut = occupied + 2 x end allowance              = 140 + 2 x 6      = 152 in
```

Slack is what will not fit another flag plus gap, so the reported count is
always the widest fill of the span. With no `--end-allowance` the tape cut
equals the occupied span.

Metric:

```bash
python3 buntingfold.py length --span 3m --flag-width 20cm --gap 10cm --end-allowance 15cm --metric
# flags 10 · occupied 2.90 m · slack 10 cm · tape cut 3.20 m
```

## `fabric` — how much fabric before you cut

| Option | Required | Meaning |
| --- | --- | --- |
| `--flags` | yes | number of flags (1 or more) |
| `--flag-width` | yes | finished flag width |
| `--flag-height` | yes | finished flag height |
| `--seam` | no (default `0in`) | seam allowance added on **each** edge |
| `--fabric-width` | yes | usable fabric width |
| `--waste` | no (default `0`) | waste percentage, 0-100 (`10` or `10%`) |

```bash
python3 buntingfold.py fabric --flags 12 --flag-width 8in --flag-height 10in \
    --seam 0.5in --fabric-width 44in --waste 10
```

```
  cut size each     9.00 in x 11.00 in (seam included)
  cut area          1306.80 sq in
  linear length     29.70 in
  yardage           0.83 yd
  metres            0.75 m
```

Method (printed with the report):

```
cut size = flag width + 2 x seam          = 8 + 2 x 0.5 = 9 in, 10 + 2 x 0.5 = 11 in
cut area = flags x cut w x cut h x (1+w)  = 12 x 9 x 11 x 1.10 = 1306.80 sq in
linear   = cut area / fabric width        = 1306.80 / 44 = 29.70 in = 0.83 yd = 0.75 m
```

The estimate is a **bounding rectangle plus waste** — an honest overestimate for
triangular flags. It does not attempt pattern nesting; the note in the report
tells you how many cuts fit across the fabric width as a starting point.

`--metric` leads with metres and still prints the yardage:

```bash
python3 buntingfold.py fabric --flags 12 --flag-width 8in --flag-height 10in \
    --seam 0.5in --fabric-width 44in --waste 10 --metric
# linear length 0.75 m · yardage 0.83 yd · cut area in sq cm
```

## `grommets` — where the grommets go

| Option | Required | Meaning |
| --- | --- | --- |
| `--length` | yes | finished tape or banner length |
| `--spacing` | yes | **maximum** distance between grommets |
| `--inset` | yes | distance from each end to the first grommet |

```bash
python3 buntingfold.py grommets --length 12ft --spacing 2ft --inset 2in
```

```
  grommets          7
  actual spacing    23.33 in (1 ft 11.33 in)
  first position    2 in
  last position     142 in (11 ft 10 in)

checklist
   1.         2 in  left end
   2.     25.33 in
   ...
   7.       142 in  right end
```

Positions are `inset + i x actual spacing`, so the first and last grommets land
exactly on their insets and there is never a tiny final gap. When the requested
spacing does not divide the span evenly, the report says so and prints the actual
gap it used.

## Errors and exit codes

- `0` — success.
- `2` — invalid input or bad usage. The message names the offending option or
  token, a hint follows, and there is never a traceback.

```
$ buntingfold length --span -3ft --flag-width 8in --gap 4in
error: span must be greater than 0
hint:  span was -36 in

$ buntingfold fabric --flags 12 --flag-width 8in --flag-height 10in \
      --seam 0.5in --fabric-width 44in --waste 150
error: waste must be between 0 and 100

$ buntingfold sparkle
error: unknown command 'sparkle'
hint:  choose one of: length, fabric, grommets, help - run `buntingfold --help`
```

Results go to stdout; errors and hints go to stderr, so `buntingfold ... > plan.txt`
keeps the report clean.

## Scripting it

`--json` prints a stable object: `command`, `units`, `inputs`, `result` (raw
numbers, inches as `*_in`), and `display` (the formatted strings).

```bash
python3 buntingfold.py length --span 12ft --flag-width 8in --gap 4in \
    --end-allowance 6in --json
```

```json
{
  "command": "length",
  "units": "imperial",
  "inputs": {"span_in": 144.0, "flag_width_in": 8.0, "gap_in": 4.0, "end_allowance_in": 6.0},
  "result": {"flag_count": 12, "occupied_in": 140.0, "slack_in": 4.0, "tape_cut_in": 152.0},
  "display": {"span": "144 in (12 ft)", "occupied": "140 in (11 ft 8 in)",
              "slack": "4 in", "tape_cut": "152 in (12 ft 8 in)"}
}
```

Colour is used only on a TTY, and `--no-color` or `NO_COLOR=1` turns it off
entirely.
