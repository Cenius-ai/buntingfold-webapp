#!/usr/bin/env python3
"""BuntingFold - flag bunting length, fabric yardage, and grommet checklists.

A single-file, standard-library-only CLI for people making bunting: work out
how many flags fit a span and how much tape to cut, estimate fabric yardage
before cutting, and print a numbered grommet placement checklist.

Every internal length is an exact ``Fraction`` of an inch, so the arithmetic
never drifts; rounding happens only when a value is formatted for display.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import textwrap
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from typing import NoReturn, Sequence

APP_NAME = "BuntingFold"
VERSION = "1.0.0"

# --- design tokens -------------------------------------------------------
# Terminal dark, calm-precise, monospace. One accent, never colour alone.
# Accent: oklch(0.58 0.12 273) == #6374c1, used for the wordmark only.
ACCENT_RGB = (99, 116, 193)
RULE_CHAR = "\u2500"
RULE_WIDTH = 62
LABEL_WIDTH = 18
WRAP_WIDTH = 76

# --- unit table (1 in = 2.54 cm exactly, so every imperial unit is exact) --
INCHES_PER_UNIT: dict[str, Fraction] = {
    "in": Fraction(1),
    "inch": Fraction(1),
    "inches": Fraction(1),
    "ft": Fraction(12),
    "foot": Fraction(12),
    "feet": Fraction(12),
    "yd": Fraction(36),
    "yard": Fraction(36),
    "yards": Fraction(36),
    "cm": Fraction(50, 127),
    "centimetre": Fraction(50, 127),
    "centimeter": Fraction(50, 127),
    "m": Fraction(5000, 127),
    "metre": Fraction(5000, 127),
    "meter": Fraction(5000, 127),
}
CM_PER_INCH = Fraction(254, 100)
SQ_CM_PER_SQ_INCH = CM_PER_INCH * CM_PER_INCH
METRES_PER_INCH = CM_PER_INCH / 100

UNIT_HINT = "add a unit from yd, ft, in, cm or m, e.g. 12ft 6in, 12.5ft, 44in, 150cm, 3m"
ZERO = Fraction(0)

_COLOUR = False


# --- errors --------------------------------------------------------------
class ValidationError(Exception):
    """A user-input problem: reported on stderr, never as a traceback."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


# --- measurement parsing and formatting ----------------------------------
_MEASURE_TOKEN = re.compile(r"(?P<number>[-+]?\d+(?:\.\d+)?)\s*(?P<unit>[A-Za-z]+)")


@dataclass(frozen=True, slots=True)
class Measurement:
    """A parsed measurement; ``inches`` is the canonical internal unit."""

    raw: str
    unit: str
    inches: Fraction


def parse_measurement(text: str, field: str) -> Measurement:
    """Parse ``12ft 6in``, ``12.5ft``, ``150cm``, ``3m`` ... into inches."""
    raw = (text or "").strip()
    if not raw:
        raise ValidationError(f"{field}: empty measurement", hint=UNIT_HINT)

    total = ZERO
    unit = ""
    cursor = 0
    for token in _MEASURE_TOKEN.finditer(raw):
        if raw[cursor:token.start()].strip():
            raise _unparsable(raw, field)
        unit = token.group("unit").lower()
        scale = INCHES_PER_UNIT.get(unit)
        if scale is None:
            raise ValidationError(
                f"{field}: invalid measurement '{raw}' - unknown unit '{token.group('unit')}'",
                hint=UNIT_HINT,
            )
        total += Fraction(Decimal(token.group("number"))) * scale
        cursor = token.end()

    if cursor == 0 or raw[cursor:].strip():
        raise _unparsable(raw, field)
    return Measurement(raw=raw, unit=unit, inches=total)


def _unparsable(raw: str, field: str) -> ValidationError:
    return ValidationError(f"{field}: invalid measurement '{raw}'", hint=UNIT_HINT)


def parse_percentage(text: str, field: str) -> Fraction:
    """Parse a 0-100 percentage such as ``10`` or ``12.5%``."""
    raw = (text or "").strip().rstrip("%").strip()
    if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", raw):
        raise ValidationError(
            f"{field}: invalid percentage '{text}'",
            hint="give a number between 0 and 100, e.g. --waste 10",
        )
    return Fraction(Decimal(raw))


def _quantize(value: Fraction, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        exact = Decimal(value.numerator) / Decimal(value.denominator)
        return exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def fmt_number(value: Fraction, places: int = 2) -> str:
    """Round half-up for display and trim trailing zeros: 140.00 -> 140."""
    text = format(_quantize(value, places), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def fmt_fixed(value: Fraction, places: int = 2) -> str:
    return format(_quantize(value, places), "f")


def fmt_imperial(inches: Fraction) -> str:
    return f"{fmt_number(inches)} in"


def fmt_feet_inches(inches: Fraction) -> str | None:
    """A ``11 ft 8 in`` companion for values an inch column reads badly in."""
    if abs(inches) < 12:
        return None
    feet = int(inches // 12)
    rest = inches - feet * 12
    return f"{feet} ft" if rest == 0 else f"{feet} ft {fmt_number(rest)} in"


def fmt_metric(inches: Fraction) -> str:
    centimetres = inches * CM_PER_INCH
    if abs(centimetres) >= 100:
        return f"{fmt_fixed(centimetres / 100)} m"
    return f"{fmt_number(centimetres)} cm"


def fmt_length(inches: Fraction, metric: bool) -> str:
    """Primary display unit for a length, with an imperial companion."""
    if metric:
        return fmt_metric(inches)
    detail = fmt_feet_inches(inches)
    return f"{fmt_imperial(inches)} ({detail})" if detail else fmt_imperial(inches)


def fmt_compact(inches: Fraction, metric: bool) -> str:
    """A unit-only value for tables where the ft companion adds noise."""
    return fmt_metric(inches) if metric else fmt_imperial(inches)


def fmt_working(inches: Fraction, metric: bool) -> str:
    """The unit used inside the equation breakdown (cm for metric)."""
    if metric:
        return f"{fmt_number(inches * CM_PER_INCH)} cm"
    return f"{fmt_number(inches)} in"


# --- shared validation ---------------------------------------------------
def require_positive(value: Fraction, field: str) -> Fraction:
    if value <= 0:
        raise ValidationError(
            f"{field} must be greater than 0",
            hint=f"{field} was {fmt_imperial(value)}",
        )
    return value


def require_non_negative(value: Fraction, field: str) -> Fraction:
    if value < 0:
        raise ValidationError(
            f"{field} must be 0 or greater",
            hint=f"{field} was {fmt_imperial(value)}",
        )
    return value


def require_flag_count(count: int) -> int:
    if count < 1:
        raise ValidationError("flags must be at least 1", hint=f"flags was {count}")
    return count


def require_percentage(value: Fraction, field: str) -> Fraction:
    if not ZERO <= value <= 100:
        raise ValidationError(
            f"{field} must be between 0 and 100",
            hint=f"{field} was {fmt_number(value)} - use 0 for no waste buffer",
        )
    return value


# --- models --------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class BuntingLayout:
    span_in: Fraction
    flag_width_in: Fraction
    gap_in: Fraction
    end_allowance_in: Fraction
    flag_count: int
    occupied_in: Fraction
    slack_in: Fraction
    tape_cut_in: Fraction


@dataclass(frozen=True, slots=True)
class FabricEstimate:
    flag_count: int
    flag_width_in: Fraction
    flag_height_in: Fraction
    seam_in: Fraction
    fabric_width_in: Fraction
    waste_pct: Fraction
    cut_width_in: Fraction
    cut_height_in: Fraction
    cut_area_sq_in: Fraction
    pieces_across: int
    linear_in: Fraction
    linear_yards: Fraction
    linear_metres: Fraction


@dataclass(frozen=True, slots=True)
class GrommetPlan:
    total_length_in: Fraction
    spacing_in: Fraction
    inset_in: Fraction
    usable_in: Fraction
    gap_count: int
    grommet_count: int
    positions_in: tuple[Fraction, ...]
    actual_spacing_in: Fraction

    def checklist(self, metric: bool = False) -> list[str]:
        """Numbered lines: ``1.  2 in  left end`` and so on."""
        lines = []
        for index, position in enumerate(self.positions_in, start=1):
            if index == 1:
                marker = "left end"
            elif index == self.grommet_count:
                marker = "right end"
            else:
                marker = ""
            lines.append(f"{index:>4}. {fmt_compact(position, metric):>12}  {marker}".rstrip())
        return lines


# --- calculations --------------------------------------------------------
def compute_layout(
    span_in: Fraction,
    flag_width_in: Fraction,
    gap_in: Fraction,
    end_allowance_in: Fraction,
) -> BuntingLayout:
    """Fit as many flags as the span allows; keep the remainder as slack."""
    require_positive(span_in, "span")
    require_positive(flag_width_in, "flag-width")
    require_non_negative(gap_in, "gap")
    require_non_negative(end_allowance_in, "end-allowance")

    if span_in < flag_width_in:
        raise ValidationError(
            f"span {fmt_imperial(span_in)} is shorter than one flag "
            f"({fmt_imperial(flag_width_in)})",
            hint="widen --span or narrow --flag-width",
        )

    # n * width + (n - 1) * gap <= span  <=>  n <= (span + gap) / (width + gap)
    flag_count = int(math.floor((span_in + gap_in) / (flag_width_in + gap_in)))
    occupied_in = flag_count * flag_width_in + (flag_count - 1) * gap_in
    return BuntingLayout(
        span_in=span_in,
        flag_width_in=flag_width_in,
        gap_in=gap_in,
        end_allowance_in=end_allowance_in,
        flag_count=flag_count,
        occupied_in=occupied_in,
        slack_in=span_in - occupied_in,
        tape_cut_in=occupied_in + 2 * end_allowance_in,
    )


def compute_fabric(
    flag_count: int,
    flag_width_in: Fraction,
    flag_height_in: Fraction,
    seam_in: Fraction,
    fabric_width_in: Fraction,
    waste_pct: Fraction,
) -> FabricEstimate:
    """Bounding-rectangle area plus a waste factor - a deliberate overestimate."""
    require_flag_count(flag_count)
    require_positive(flag_width_in, "flag-width")
    require_positive(flag_height_in, "flag-height")
    require_non_negative(seam_in, "seam")
    require_positive(fabric_width_in, "fabric-width")
    require_percentage(waste_pct, "waste")

    cut_width_in = flag_width_in + 2 * seam_in
    cut_height_in = flag_height_in + 2 * seam_in
    cut_area_sq_in = flag_count * cut_width_in * cut_height_in * (1 + waste_pct / 100)
    linear_in = cut_area_sq_in / fabric_width_in
    return FabricEstimate(
        flag_count=flag_count,
        flag_width_in=flag_width_in,
        flag_height_in=flag_height_in,
        seam_in=seam_in,
        fabric_width_in=fabric_width_in,
        waste_pct=waste_pct,
        cut_width_in=cut_width_in,
        cut_height_in=cut_height_in,
        cut_area_sq_in=cut_area_sq_in,
        pieces_across=int(fabric_width_in // cut_width_in),
        linear_in=linear_in,
        linear_yards=linear_in / 36,
        linear_metres=linear_in * METRES_PER_INCH,
    )


def compute_grommets(
    total_length_in: Fraction,
    spacing_in: Fraction,
    inset_in: Fraction,
) -> GrommetPlan:
    """Evenly space grommets between the two insets, never a tiny end gap."""
    require_positive(total_length_in, "length")
    require_positive(spacing_in, "spacing")
    require_non_negative(inset_in, "inset")

    usable_in = total_length_in - 2 * inset_in
    if usable_in <= 0:
        raise ValidationError(
            f"inset {fmt_imperial(inset_in)} is too large for length "
            f"{fmt_imperial(total_length_in)}",
            hint="2 x inset must be less than length",
        )

    gap_count = int(math.ceil(usable_in / spacing_in))
    actual_spacing_in = usable_in / gap_count
    positions = tuple(
        inset_in + actual_spacing_in * index for index in range(gap_count + 1)
    )
    return GrommetPlan(
        total_length_in=total_length_in,
        spacing_in=spacing_in,
        inset_in=inset_in,
        usable_in=usable_in,
        gap_count=gap_count,
        grommet_count=gap_count + 1,
        positions_in=positions,
        actual_spacing_in=actual_spacing_in,
    )


# --- report rendering ----------------------------------------------------
def _accent(text: str) -> str:
    if not _COLOUR:
        return text
    red, green, blue = ACCENT_RGB
    return f"\033[38;2;{red};{green};{blue}m{text}\033[0m"


def _row(label: str, value: str) -> str:
    return f"  {label:<{LABEL_WIDTH}}{value}"


def _header(title: str, metric: bool) -> list[str]:
    units = "metric (cm / m)" if metric else "imperial (in / ft)"
    return [
        f"{_accent(APP_NAME)} {VERSION} \u00b7 {title}",
        RULE_CHAR * RULE_WIDTH,
        _row("units", units),
        "",
    ]


def _notes_block(notes: Sequence[str]) -> list[str]:
    block: list[str] = []
    for note in notes:
        block.extend(
            textwrap.wrap(
                note, width=WRAP_WIDTH, initial_indent="  - ", subsequent_indent="    "
            )
        )
    return (["", "notes"] + block) if block else []


def render_length(layout: BuntingLayout, metric: bool) -> list[str]:
    def working(value: Fraction) -> str:
        return fmt_working(value, metric)

    def shown(value: Fraction) -> str:
        return fmt_length(value, metric)

    def compact(value: Fraction) -> str:
        return fmt_compact(value, metric)

    lines = _header("bunting length plan", metric)
    lines += [
        _row("span", shown(layout.span_in)),
        _row("flag width", shown(layout.flag_width_in)),
        _row("gap", shown(layout.gap_in)),
        _row("end allowance", shown(layout.end_allowance_in)),
        RULE_CHAR * RULE_WIDTH,
        _row("flags", str(layout.flag_count)),
        _row("occupied span", shown(layout.occupied_in)),
        _row("slack", shown(layout.slack_in)),
        _row("tape cut", shown(layout.tape_cut_in)),
        "",
        "equations",
        "  flags    = floor((span + gap) / (flag width + gap))",
        f"           = floor(({working(layout.span_in)} + {working(layout.gap_in)})"
        f" / ({working(layout.flag_width_in)} + {working(layout.gap_in)}))",
        f"           = floor({working(layout.span_in + layout.gap_in)}"
        f" / {working(layout.flag_width_in + layout.gap_in)}) = {layout.flag_count}",
        "  occupied = flags x flag width + (flags - 1) x gap",
        f"           = {layout.flag_count} x {working(layout.flag_width_in)}"
        f" + {layout.flag_count - 1} x {working(layout.gap_in)}"
        f" = {working(layout.occupied_in)}",
        "  tape cut = occupied + 2 x end allowance",
        f"           = {working(layout.occupied_in)}"
        f" + 2 x {working(layout.end_allowance_in)} = {working(layout.tape_cut_in)}",
    ]
    next_flag = layout.flag_width_in + layout.gap_in
    lines += _notes_block(
        [
            f"slack of {compact(layout.slack_in)} is less than one more flag plus gap "
            f"({compact(next_flag)}), so {layout.flag_count} flags is the widest fill "
            "of this span.",
            f"tape cut adds {compact(layout.end_allowance_in)} at each end for tying off; "
            "with no end allowance the tape cut equals the occupied span "
            f"({compact(layout.occupied_in)}).",
        ]
    )
    return lines


def render_fabric(estimate: FabricEstimate, metric: bool) -> list[str]:
    # Working units for the breakdown follow the display mode, so a metric run
    # never mixes inches into a centimetre explanation.
    scale = CM_PER_INCH if metric else Fraction(1)
    unit = "cm" if metric else "in"

    def qty(value: Fraction) -> str:
        return f"{fmt_number(value * scale)} {unit}"

    def area_of(value: Fraction) -> str:
        if metric:
            return f"{fmt_fixed(value * SQ_CM_PER_SQ_INCH)} sq cm"
        return f"{fmt_fixed(value)} sq in"

    def linear_of(value: Fraction) -> str:
        return f"{fmt_fixed(value * scale)} {unit}"

    rows = [
        _row("flags", str(estimate.flag_count)),
        _row("flag width", fmt_length(estimate.flag_width_in, metric)),
        _row("flag height", fmt_length(estimate.flag_height_in, metric)),
        _row("seam allowance", fmt_length(estimate.seam_in, metric)),
        _row("fabric width", fmt_length(estimate.fabric_width_in, metric)),
        _row("waste", f"{fmt_number(estimate.waste_pct)}%"),
        RULE_CHAR * RULE_WIDTH,
        _row("cut size each", f"{linear_of(estimate.cut_width_in)} x "
                              f"{linear_of(estimate.cut_height_in)} (seam included)"),
        _row("cut area", area_of(estimate.cut_area_sq_in)),
    ]
    # Metric runs lead with metres; imperial runs lead with inches and still
    # print the metre equivalent, so both figures are always on screen.
    if metric:
        rows.append(_row("linear length", f"{fmt_fixed(estimate.linear_metres)} m"))
        rows.append(_row("yardage", f"{fmt_fixed(estimate.linear_yards)} yd"))
        linear_line = (
            f"           = {area_of(estimate.cut_area_sq_in)} / "
            f"{qty(estimate.fabric_width_in)} = {linear_of(estimate.linear_in)}; "
            f"{linear_of(estimate.linear_in)} / 100 = "
            f"{fmt_fixed(estimate.linear_metres)} m"
        )
    else:
        rows.append(_row("linear length", linear_of(estimate.linear_in)))
        rows.append(_row("yardage", f"{fmt_fixed(estimate.linear_yards)} yd"))
        rows.append(_row("metres", f"{fmt_fixed(estimate.linear_metres)} m"))
        linear_line = (
            f"           = {area_of(estimate.cut_area_sq_in)} / "
            f"{qty(estimate.fabric_width_in)} = {linear_of(estimate.linear_in)}; "
            f"{linear_of(estimate.linear_in)} / 36 = "
            f"{fmt_fixed(estimate.linear_yards)} yd"
        )

    lines = _header("fabric yardage estimate", metric) + rows + [
        "",
        "method",
        "  cut size = flag width + 2 x seam, flag height + 2 x seam",
        f"           = {qty(estimate.flag_width_in)} + 2 x {qty(estimate.seam_in)}"
        f" = {qty(estimate.cut_width_in)}; {qty(estimate.flag_height_in)} + 2 x "
        f"{qty(estimate.seam_in)} = {qty(estimate.cut_height_in)}",
        "  cut area = flags x cut width x cut height x (1 + waste)",
        f"           = {estimate.flag_count} x {qty(estimate.cut_width_in)} x "
        f"{qty(estimate.cut_height_in)} x {fmt_fixed(1 + estimate.waste_pct / 100)}"
        f" = {area_of(estimate.cut_area_sq_in)}",
        "  linear   = cut area / fabric width, then convert to yards or metres",
        linear_line,
        f"           = {fmt_fixed(estimate.linear_yards)} yd is "
        f"{fmt_fixed(estimate.linear_metres)} m",
    ]

    notes = [
        "bounding-rectangle estimate: triangular flag cuts need less fabric, so treat "
        "this as a safe upper bound rather than a nesting plan."
    ]
    if estimate.pieces_across >= 1:
        notes.append(
            f"fabric width {qty(estimate.fabric_width_in)} fits "
            f"{estimate.pieces_across} cut(s) of {qty(estimate.cut_width_in)} across - "
            "a starting guide for laying out the cuts, not an optimised layout."
        )
    lines += _notes_block(notes)
    return lines


def render_grommets(plan: GrommetPlan, metric: bool) -> list[str]:
    def shown(value: Fraction) -> str:
        return fmt_length(value, metric)

    def compact(value: Fraction) -> str:
        return fmt_compact(value, metric)

    lines = _header("grommet placement checklist", metric)
    lines += [
        _row("length", shown(plan.total_length_in)),
        _row("requested spacing", shown(plan.spacing_in)),
        _row("end inset", shown(plan.inset_in)),
        RULE_CHAR * RULE_WIDTH,
        _row("grommets", str(plan.grommet_count)),
        _row("actual spacing", shown(plan.actual_spacing_in)),
        _row("first position", shown(plan.positions_in[0])),
        _row("last position", shown(plan.positions_in[-1])),
        "",
        "checklist",
        *plan.checklist(metric=metric),
    ]

    notes: list[str] = []
    if plan.spacing_in >= plan.usable_in:
        notes.append(
            f"requested spacing {compact(plan.spacing_in)} is wider than the "
            f"{compact(plan.usable_in)} between the insets, so only the two inset "
            "grommets are needed."
        )
    elif plan.actual_spacing_in != plan.spacing_in:
        notes.append(
            f"requested spacing {compact(plan.spacing_in)} does not divide the "
            f"{compact(plan.usable_in)} between insets evenly; the "
            f"{plan.gap_count} gaps are {compact(plan.actual_spacing_in)} each, which "
            "keeps the first and last grommets on their insets."
        )
    else:
        notes.append(
            "requested spacing divides the span between insets evenly: "
            f"{plan.gap_count} gaps of {compact(plan.actual_spacing_in)} each."
        )
    notes.append(
        "positions are measured from the left end of the tape; the last grommet sits "
        f"{fmt_compact(plan.inset_in, metric)} from the right end."
    )
    lines += _notes_block(notes)
    return lines

# --- JSON payloads -------------------------------------------------------
def _number(value: Fraction) -> float:
    return round(float(value), 4)


def _layout_payload(layout: BuntingLayout, metric: bool) -> dict:
    return {
        "command": "length",
        "units": "metric" if metric else "imperial",
        "inputs": {
            "span_in": _number(layout.span_in),
            "flag_width_in": _number(layout.flag_width_in),
            "gap_in": _number(layout.gap_in),
            "end_allowance_in": _number(layout.end_allowance_in),
        },
        "result": {
            "flag_count": layout.flag_count,
            "occupied_in": _number(layout.occupied_in),
            "slack_in": _number(layout.slack_in),
            "tape_cut_in": _number(layout.tape_cut_in),
        },
        "display": {
            "span": fmt_length(layout.span_in, metric),
            "occupied": fmt_length(layout.occupied_in, metric),
            "slack": fmt_length(layout.slack_in, metric),
            "tape_cut": fmt_length(layout.tape_cut_in, metric),
        },
    }


def _fabric_payload(estimate: FabricEstimate, metric: bool) -> dict:
    return {
        "command": "fabric",
        "units": "metric" if metric else "imperial",
        "inputs": {
            "flags": estimate.flag_count,
            "flag_width_in": _number(estimate.flag_width_in),
            "flag_height_in": _number(estimate.flag_height_in),
            "seam_in": _number(estimate.seam_in),
            "fabric_width_in": _number(estimate.fabric_width_in),
            "waste_pct": _number(estimate.waste_pct),
        },
        "result": {
            "cut_width_in": _number(estimate.cut_width_in),
            "cut_height_in": _number(estimate.cut_height_in),
            "cut_area_sq_in": _number(estimate.cut_area_sq_in),
            "linear_in": _number(estimate.linear_in),
            "linear_yards": _number(estimate.linear_yards),
            "linear_metres": _number(estimate.linear_metres),
            "pieces_across": estimate.pieces_across,
        },
        "display": {
            "cut_area": f"{fmt_fixed(estimate.cut_area_sq_in)} sq in",
            "linear": f"{fmt_fixed(estimate.linear_in)} in",
            "yardage": f"{fmt_fixed(estimate.linear_yards)} yd",
            "metres": f"{fmt_fixed(estimate.linear_metres)} m",
        },
    }


def _grommet_payload(plan: GrommetPlan, metric: bool) -> dict:
    return {
        "command": "grommets",
        "units": "metric" if metric else "imperial",
        "inputs": {
            "length_in": _number(plan.total_length_in),
            "spacing_in": _number(plan.spacing_in),
            "inset_in": _number(plan.inset_in),
        },
        "result": {
            "grommet_count": plan.grommet_count,
            "gap_count": plan.gap_count,
            "actual_spacing_in": _number(plan.actual_spacing_in),
            "positions_in": [_number(position) for position in plan.positions_in],
        },
        "display": {
            "actual_spacing": fmt_length(plan.actual_spacing_in, metric),
            "checklist": plan.checklist(metric=metric),
        },
    }


# --- option plumbing -----------------------------------------------------
def _measure_option(raw: str | None, option: str) -> Fraction:
    """Parse one measurement option, defaulting an omitted optional to zero."""
    if raw is None:
        return ZERO
    return parse_measurement(raw, option).inches


def _emit(lines: Sequence[str], payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("\n".join(lines))


# --- command handlers ----------------------------------------------------
def cmd_length(args: argparse.Namespace, cli: "Cli") -> int:
    layout = compute_layout(
        _measure_option(args.span, "span"),
        _measure_option(args.flag_width, "flag-width"),
        _measure_option(args.gap, "gap"),
        _measure_option(args.end_allowance, "end-allowance"),
    )
    _emit(render_length(layout, args.metric), _layout_payload(layout, args.metric), args.json)
    return 0


def cmd_fabric(args: argparse.Namespace, cli: "Cli") -> int:
    estimate = compute_fabric(
        args.flags,
        _measure_option(args.flag_width, "flag-width"),
        _measure_option(args.flag_height, "flag-height"),
        _measure_option(args.seam, "seam"),
        _measure_option(args.fabric_width, "fabric-width"),
        parse_percentage(args.waste, "waste"),
    )
    _emit(render_fabric(estimate, args.metric), _fabric_payload(estimate, args.metric), args.json)
    return 0


def cmd_grommets(args: argparse.Namespace, cli: "Cli") -> int:
    plan = compute_grommets(
        _measure_option(args.length, "length"),
        _measure_option(args.spacing, "spacing"),
        _measure_option(args.inset, "inset"),
    )
    _emit(render_grommets(plan, args.metric), _grommet_payload(plan, args.metric), args.json)
    return 0


def cmd_help(args: argparse.Namespace, cli: "Cli") -> int:
    topic = getattr(args, "topic", None)
    if topic is None:
        cli.parser.print_help()
        return 0
    subparser = cli.commands.get(topic)
    if subparser is None:
        raise ValidationError(
            f"unknown command '{topic}'",
            hint="choose one of: length, fabric, grommets",
        )
    subparser.print_help()
    return 0


# --- parser --------------------------------------------------------------
DESCRIPTION = """\
BuntingFold works out flag-bunting layouts, estimates fabric yardage, and
writes a numbered grommet checklist. Imperial by default - add --metric to
display cm/m. Inputs accept yd, ft, in, cm and m either way (1 in = 2.54 cm).
"""

EPILOG = """\
examples
  buntingfold length --span 12ft --flag-width 8in --gap 4in --end-allowance 6in
  buntingfold fabric --flags 12 --flag-width 8in --flag-height 10in \\
      --seam 0.5in --fabric-width 44in --waste 10
  buntingfold grommets --length 12ft --spacing 2ft --inset 2in
  buntingfold grommets --length 3m --spacing 50cm --inset 5cm --metric --json

options    --metric  display lengths in cm/m (every command)
           --json    machine-readable result (every command)
units      yd  ft  in  cm  m   (1 in = 2.54 cm exactly)
exit codes 0 ok, 2 invalid input or usage
"""

_FORMATTER = lambda prog: argparse.RawDescriptionHelpFormatter(  # noqa: E731
    prog, max_help_position=28, width=80
)

_REQUIRED_RE = re.compile(r"the following arguments are required: (?P<opts>.+)")
_CHOICE_RE = re.compile(r"invalid choice: '(?P<choice>[^']*)' \(choose from (?P<choices>.+)\)")
# Let `--span -3ft` reach validation instead of being read as an unknown flag.
_NEGATIVE_WITH_UNIT = re.compile(r"^-\d+(?:\.\d+)?\s*[A-Za-z]+$|^-\d+$|^-\d*\.\d+$")


@dataclass(slots=True)
class Cli:
    parser: argparse.ArgumentParser
    commands: dict[str, argparse.ArgumentParser]


class BuntingFoldParser(argparse.ArgumentParser):
    """Argparse with BuntingFold's voice: usage first, then a plain-English error."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs.setdefault("formatter_class", _FORMATTER)
        super().__init__(*args, **kwargs)
        self._negative_number_matcher = _NEGATIVE_WITH_UNIT

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        description, hint = self._friendly(message)
        _report_error(description, hint)
        self.exit(2)

    def _friendly(self, message: str) -> tuple[str, str]:
        required = _REQUIRED_RE.search(message)
        if required:
            options = [item.strip() for item in required.group("opts").split(",")]
            extra = f" (also required: {', '.join(options[1:])})" if len(options) > 1 else ""
            return (
                f"missing required option {options[0]}{extra}",
                f"run `{self.prog} --help` for the full option list",
            )
        if message.startswith("unrecognized arguments: "):
            extra = message.split(": ", 1)[1]
            return (
                f"unexpected argument(s): {extra}",
                'quote compound measurements, e.g. --span "2yd 3in" - run '
                f"`{self.prog} --help`",
            )
        choice = _CHOICE_RE.search(message)
        if choice:
            known = choice.group("choices").replace("'", "")
            return (
                f"unknown command '{choice.group('choice')}'",
                f"choose one of: {known} - run `buntingfold --help`",
            )
        return message, f"run `{self.prog} --help` for usage"


def _report_error(message: str, hint: str | None) -> None:
    sys.stderr.write(f"error: {message}\n")
    if hint:
        sys.stderr.write(f"hint:  {hint}\n")


def _add_display_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--metric",
        action="store_true",
        help="display lengths in cm/m instead of in/ft",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit a JSON result object instead of the report",
    )


def _length_parser(sub: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = sub.add_parser(
        "length",
        help="calculate flag count and tape cut for a span",
        description=(
            "Fit flags along a span and work out the tape to cut.\n"
            "Flags are spaced by --gap and the leftover becomes reported slack."
        ),
        epilog=(
            "examples\n"
            "  buntingfold length --span 12ft --flag-width 8in --gap 4in "
            "--end-allowance 6in\n"
            "  buntingfold length --span 3m --flag-width 20cm --gap 10cm --metric"
        ),
        formatter_class=_FORMATTER,
    )
    parser.add_argument(
        "--span", metavar="MEASURE", required=True,
        help="finished span end to end, e.g. 12ft or 3m",
    )
    parser.add_argument(
        "--flag-width", metavar="MEASURE", required=True,
        help="width of one flag, e.g. 8in",
    )
    parser.add_argument(
        "--gap", metavar="MEASURE", required=True,
        help="space between flags, e.g. 4in (use 0in for touching flags)",
    )
    parser.add_argument(
        "--end-allowance", metavar="MEASURE", default=None,
        help="extra tape at each end for tying off (default 0in)",
    )
    _add_display_options(parser)
    return parser


def _fabric_parser(sub: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = sub.add_parser(
        "fabric",
        help="estimate cut area and linear yardage for a set of flags",
        description=(
            "Estimate fabric for a set of flags using the bounding-rectangle\n"
            "method plus a waste factor, then divide by the fabric width."
        ),
        epilog=(
            "examples\n"
            "  buntingfold fabric --flags 12 --flag-width 8in --flag-height 10in \\\n"
            "      --seam 0.5in --fabric-width 44in --waste 10\n"
            "  buntingfold fabric --flags 12 --flag-width 20cm --flag-height 25cm \\\n"
            "      --waste 15 --metric"
        ),
        formatter_class=_FORMATTER,
    )
    parser.add_argument(
        "--flags", metavar="N", type=int, required=True,
        help="number of flags to cut (1 or more)",
    )
    parser.add_argument(
        "--flag-width", metavar="MEASURE", required=True,
        help="finished width of one flag, e.g. 8in",
    )
    parser.add_argument(
        "--flag-height", metavar="MEASURE", required=True,
        help="finished height of one flag, e.g. 10in",
    )
    parser.add_argument(
        "--seam", metavar="MEASURE", default=None,
        help="seam allowance on each edge (default 0in)",
    )
    parser.add_argument(
        "--fabric-width", metavar="MEASURE", required=True,
        help="usable width of the fabric, e.g. 44in",
    )
    parser.add_argument(
        "--waste", metavar="PCT", default="0",
        help="waste percentage from 0 to 100 (default 0)",
    )
    _add_display_options(parser)
    return parser


def _grommets_parser(sub: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = sub.add_parser(
        "grommets",
        help="generate evenly spaced grommet positions and a checklist",
        description=(
            "Place grommets between two insets. The requested spacing is treated\n"
            "as a maximum; gaps widen slightly so both ends stay on their inset."
        ),
        epilog=(
            "examples\n"
            "  buntingfold grommets --length 12ft --spacing 2ft --inset 2in\n"
            "  buntingfold grommets --length 3m --spacing 50cm --inset 5cm --metric"
        ),
        formatter_class=_FORMATTER,
    )
    parser.add_argument(
        "--length", metavar="MEASURE", required=True,
        help="finished tape or banner length, e.g. 12ft",
    )
    parser.add_argument(
        "--spacing", metavar="MEASURE", required=True,
        help="maximum distance between grommets, e.g. 2ft",
    )
    parser.add_argument(
        "--inset", metavar="MEASURE", required=True,
        help="distance from each end to the first grommet, e.g. 2in",
    )
    _add_display_options(parser)
    return parser


def _help_parser(sub: argparse._SubParsersAction) -> argparse.ArgumentParser:
    parser = sub.add_parser(
        "help",
        help="show usage, units, and examples",
        description="Show the top-level help, or the help for one command.",
        epilog="examples\n  buntingfold help\n  buntingfold help fabric",
        formatter_class=_FORMATTER,
    )
    parser.add_argument(
        "topic", nargs="?", metavar="COMMAND",
        help="length, fabric, or grommets (omit for the top-level help)",
    )
    return parser


def build_cli() -> Cli:
    parser = BuntingFoldParser(
        prog="buntingfold",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=_FORMATTER,
    )
    parser.add_argument(
        "--version", action="version", version=f"{APP_NAME} {VERSION}"
    )
    parser.add_argument(
        "--no-color", action="store_true", help="never use ANSI colour"
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>", parser_class=BuntingFoldParser)
    commands = {
        "length": _length_parser(sub),
        "fabric": _fabric_parser(sub),
        "grommets": _grommets_parser(sub),
        "help": _help_parser(sub),
    }
    return Cli(parser=parser, commands=commands)


HANDLERS = {
    "length": cmd_length,
    "fabric": cmd_fabric,
    "grommets": cmd_grommets,
    "help": cmd_help,
}


def _colour_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM", "") in ("", "dumb"):
        return False
    return sys.stdout.isatty()


def main(argv: Sequence[str] | None = None) -> int:
    global _COLOUR
    cli = build_cli()
    args = cli.parser.parse_args(argv)
    _COLOUR = _colour_enabled(getattr(args, "no_color", False))

    if args.command is None:
        cli.parser.print_help()
        return 0

    try:
        return HANDLERS[args.command](args, cli)
    except ValidationError as exc:
        _report_error(exc.message, exc.hint)
        return 2
    except BrokenPipeError:  # e.g. `buntingfold help | head`
        try:
            sys.stdout.close()
        finally:
            return 0


if __name__ == "__main__":
    sys.exit(main())
