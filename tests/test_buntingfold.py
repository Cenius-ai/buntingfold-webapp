"""Behavioural tests for BuntingFold.

The plan's acceptance criteria (T1-T9) are the specification here: parsing and
formatting, the three calculators, the wired-up commands, and the shared
validation/help contract.
"""

from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

import buntingfold as bf

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "buntingfold.py"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the CLI the way a user would, capturing both streams."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(ROOT),
    )


def length_of(text: str) -> Fraction:
    return bf.parse_measurement(text, "value").inches


# --- T2: measurement parsing and formatting ------------------------------
@pytest.mark.parametrize(
    ("text", "expected_inches"),
    [
        ("12ft 6in", 150),
        ("12.5ft", 150),
        ("2yd 3in", 75),
        ("0.5in", Fraction(1, 2)),
        ("1in", 1),
    ],
)
def test_parses_imperial_expressions(text: str, expected_inches: int) -> None:
    assert length_of(text) == expected_inches


def test_parses_metric_units_exactly() -> None:
    assert float(length_of("150cm")) == pytest.approx(59.06, abs=0.01)
    assert float(length_of("3m")) == pytest.approx(118.11, abs=0.01)
    # 3 m is exactly 300 cm, and 300 cm is exactly 3 m again.
    assert length_of("3m") * bf.CM_PER_INCH == 300
    assert length_of("150cm") * bf.CM_PER_INCH == 150


def test_metric_output_switches_to_metres() -> None:
    assert bf.fmt_metric(length_of("150cm")) == "1.50 m"
    assert bf.fmt_metric(length_of("3m")) == "3.00 m"
    assert bf.fmt_metric(length_of("5cm")) == "5 cm"


def test_invalid_measurement_names_the_token() -> None:
    with pytest.raises(bf.ValidationError) as caught:
        bf.parse_measurement("12x", "span")
    assert "12x" in caught.value.message


def test_measurement_without_a_unit_is_rejected() -> None:
    with pytest.raises(bf.ValidationError) as caught:
        bf.parse_measurement("12", "span")
    assert "12" in caught.value.message


def test_negative_measurement_parses_then_fails_positive_check() -> None:
    assert length_of("-3ft") == -36
    with pytest.raises(bf.ValidationError) as caught:
        bf.require_positive(length_of("-3ft"), "span")
    assert caught.value.message == "span must be greater than 0"


# --- T3: bunting layout -------------------------------------------------
def test_layout_matches_the_worked_example() -> None:
    layout = bf.compute_layout(length_of("12ft"), length_of("8in"), length_of("4in"), length_of("6in"))
    assert layout.flag_count == 12
    assert layout.occupied_in == 140
    assert layout.slack_in == 4
    assert layout.tape_cut_in == 152


def test_layout_without_end_allowance_cuts_the_occupied_span() -> None:
    layout = bf.compute_layout(length_of("12ft"), length_of("8in"), length_of("4in"), Fraction(0))
    assert layout.tape_cut_in == 140


@pytest.mark.parametrize("span", ["4ft", "9ft 3in", "12ft", "17ft 6in", "3m"])
def test_flag_count_is_the_widest_fill_that_fits(span: str) -> None:
    width, gap = length_of("8in"), length_of("4in")
    layout = bf.compute_layout(length_of(span), width, gap, Fraction(0))
    assert layout.occupied_in <= layout.span_in
    one_more = (layout.flag_count + 1) * width + layout.flag_count * gap
    assert one_more > layout.span_in


def test_layout_rejects_a_span_shorter_than_one_flag() -> None:
    with pytest.raises(bf.ValidationError) as caught:
        bf.compute_layout(length_of("6in"), length_of("8in"), Fraction(0), Fraction(0))
    assert "shorter than one flag" in caught.value.message


# --- T4: the length command --------------------------------------------
def test_length_command_reports_the_worked_example() -> None:
    result = run(
        "length", "--span", "12ft", "--flag-width", "8in", "--gap", "4in",
        "--end-allowance", "6in",
    )
    assert result.returncode == 0
    output = result.stdout
    assert "flags             12" in output
    assert "140 in" in output
    assert "152 in" in output
    assert "slack" in output


def test_length_command_prints_equation_lines() -> None:
    result = run(
        "length", "--span", "12ft", "--flag-width", "8in", "--gap", "4in",
        "--end-allowance", "6in",
    )
    output = result.stdout
    assert "equations" in output
    assert "floor(" in output
    assert "x flag width + (flags - 1) x gap" in output
    assert "2 x end allowance" in output


def test_length_command_in_metric() -> None:
    result = run(
        "length", "--span", "3m", "--flag-width", "20cm", "--gap", "10cm",
        "--end-allowance", "15cm", "--metric",
    )
    assert result.returncode == 0
    assert "10" in result.stdout
    assert "3.20 m" in result.stdout


def test_length_json_contract() -> None:
    result = run(
        "length", "--span", "12ft", "--flag-width", "8in", "--gap", "4in",
        "--end-allowance", "6in", "--json",
    )
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["command"] == "length"
    assert payload["units"] == "imperial"
    assert payload["result"]["flag_count"] == 12
    assert payload["result"]["occupied_in"] == pytest.approx(140.0)
    assert payload["result"]["slack_in"] == pytest.approx(4.0)
    assert payload["result"]["tape_cut_in"] == pytest.approx(152.0)


# --- T5: fabric yardage -------------------------------------------------
def test_fabric_matches_the_worked_example() -> None:
    estimate = bf.compute_fabric(
        12, length_of("8in"), length_of("10in"), length_of("0.5in"),
        length_of("44in"), Fraction(10),
    )
    assert float(estimate.cut_area_sq_in) == pytest.approx(1306.80, abs=0.005)
    assert float(estimate.linear_in) == pytest.approx(29.70, abs=0.005)
    assert bf.fmt_fixed(estimate.linear_yards) == "0.83"
    assert bf.fmt_fixed(estimate.linear_metres) == "0.75"


def test_fabric_without_waste_is_the_raw_cut_area() -> None:
    estimate = bf.compute_fabric(
        12, length_of("8in"), length_of("10in"), length_of("0.5in"),
        length_of("44in"), Fraction(0),
    )
    assert float(estimate.cut_area_sq_in) == pytest.approx(1188.00, abs=0.005)
    assert bf.fmt_fixed(estimate.linear_yards) == "0.75"


def test_fabric_waste_factor_scales_exactly() -> None:
    base = bf.compute_fabric(
        12, length_of("8in"), length_of("10in"), length_of("0.5in"),
        length_of("44in"), Fraction(0),
    )
    padded = bf.compute_fabric(
        12, length_of("8in"), length_of("10in"), length_of("0.5in"),
        length_of("44in"), Fraction(10),
    )
    assert padded.cut_area_sq_in == base.cut_area_sq_in * Fraction(11, 10)


def test_fabric_computes_pieces_across_the_fabric_width() -> None:
    estimate = bf.compute_fabric(
        12, length_of("8in"), length_of("10in"), length_of("0.5in"),
        length_of("44in"), Fraction(10),
    )
    assert estimate.cut_width_in == 9
    assert estimate.pieces_across == 4


# --- T6: the fabric command --------------------------------------------
def test_fabric_command_prints_area_yards_and_metres() -> None:
    result = run(
        "fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
        "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10",
    )
    assert result.returncode == 0
    output = result.stdout
    assert "1306.80 sq in" in output
    assert "29.70 in" in output
    assert "0.83 yd" in output
    assert "0.75 m" in output


def test_fabric_command_metric_leads_with_metres() -> None:
    result = run(
        "fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
        "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10", "--metric",
    )
    assert result.returncode == 0
    output = result.stdout
    assert "linear length     0.75 m" in output
    assert "yardage           0.83 yd" in output
    assert "sq cm" in output
    assert output.index("linear length") < output.index("  yardage")


def test_fabric_json_contract() -> None:
    result = run(
        "fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
        "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10", "--json",
    )
    payload = json.loads(result.stdout)
    assert payload["command"] == "fabric"
    assert payload["result"]["cut_area_sq_in"] == pytest.approx(1306.8)
    assert payload["result"]["linear_yards"] == pytest.approx(0.825)
    assert payload["result"]["linear_metres"] == pytest.approx(0.7544, abs=0.001)


# --- T7: grommet planning ----------------------------------------------
def test_grommet_plan_matches_the_worked_example() -> None:
    plan = bf.compute_grommets(length_of("12ft"), length_of("2ft"), length_of("2in"))
    assert plan.grommet_count == 7
    assert plan.positions_in[0] == 2
    assert plan.positions_in[-1] == 142
    assert float(plan.actual_spacing_in) == pytest.approx(23.33, abs=0.005)


def test_grommet_positions_are_evenly_spaced_between_the_insets() -> None:
    plan = bf.compute_grommets(length_of("12ft"), length_of("2ft"), length_of("2in"))
    gaps = {plan.positions_in[i + 1] - plan.positions_in[i] for i in range(plan.gap_count)}
    assert len(gaps) == 1
    assert gaps == {plan.actual_spacing_in}


def test_grommet_checklist_is_numbered_one_through_seven() -> None:
    plan = bf.compute_grommets(length_of("12ft"), length_of("2ft"), length_of("2in"))
    lines = plan.checklist()
    assert len(lines) == 7
    for index, line in enumerate(lines, start=1):
        assert line.strip().startswith(f"{index}.")
    assert "2 in" in lines[0]
    assert "142 in" in lines[-1]
    assert "left end" in lines[0] and "right end" in lines[-1]


def test_grommets_never_leave_a_tiny_final_gap() -> None:
    plan = bf.compute_grommets(length_of("12ft"), length_of("2ft"), length_of("2in"))
    assert plan.actual_spacing_in <= plan.spacing_in
    assert plan.actual_spacing_in * plan.gap_count == plan.usable_in


# --- T8: the grommets command -----------------------------------------
def test_grommets_command_prints_checklist_and_spacing_note() -> None:
    result = run("grommets", "--length", "12ft", "--spacing", "2ft", "--inset", "2in")
    assert result.returncode == 0
    output = result.stdout
    assert "grommets          7" in output
    assert "23.33 in" in output
    checklist_lines = [line for line in output.splitlines() if line.strip()[:2] in
                       {f"{n}." for n in range(1, 8)}]
    assert len(checklist_lines) == 7


def test_grommets_command_in_metric() -> None:
    result = run(
        "grommets", "--length", "3m", "--spacing", "50cm", "--inset", "5cm", "--metric",
    )
    assert result.returncode == 0
    output = result.stdout
    assert "grommets          7" in output
    assert "cm" in output or " m" in output
    assert "48.33 cm" in output


def test_grommets_json_contract() -> None:
    result = run(
        "grommets", "--length", "12ft", "--spacing", "2ft", "--inset", "2in", "--json",
    )
    payload = json.loads(result.stdout)
    assert payload["command"] == "grommets"
    assert payload["result"]["grommet_count"] == 7
    assert payload["result"]["positions_in"][0] == pytest.approx(2.0)
    assert payload["result"]["positions_in"][-1] == pytest.approx(142.0)
    assert len(payload["display"]["checklist"]) == 7


# --- T9: validation, help, and exit codes ------------------------------
@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("length", "--span", "-3ft", "--flag-width", "8in", "--gap", "4in"),
         "span must be greater than 0"),
        (("length", "--span", "12ft", "--flag-width", "0in", "--gap", "4in"),
         "flag-width must be greater than 0"),
        (("fabric", "--flags", "0", "--flag-width", "8in", "--flag-height", "10in",
          "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10"),
         "flags must be at least 1"),
        (("grommets", "--length", "12ft", "--spacing", "0in", "--inset", "2in"),
         "spacing must be greater than 0"),
        (("fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
          "--seam", "0.5in", "--fabric-width", "44in", "--waste", "150"),
         "waste must be between 0 and 100"),
        (("grommets", "--length", "12ft", "--spacing", "2ft", "--inset", "7ft"),
         "too large for length"),
        (("length", "--span", "12x", "--flag-width", "8in", "--gap", "4in"),
         "invalid measurement '12x'"),
    ],
)
def test_bad_input_exits_2_with_a_field_message(args: tuple[str, ...], message: str) -> None:
    result = run(*args)
    assert result.returncode == 2
    assert message in result.stderr
    assert "Traceback" not in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("command", ["length", "fabric", "grommets"])
def test_per_command_help_exits_zero(command: str) -> None:
    result = run(command, "--help")
    assert result.returncode == 0
    assert "usage: buntingfold" in result.stdout
    assert "--metric" in result.stdout


def test_top_level_help_lists_commands_and_metric() -> None:
    result = run("--help")
    assert result.returncode == 0
    for word in ("length", "fabric", "grommets", "--metric"):
        assert word in result.stdout


def test_bare_invocation_prints_help_and_exits_zero() -> None:
    result = run()
    assert result.returncode == 0
    assert "usage: buntingfold" in result.stdout


def test_help_command_accepts_a_topic() -> None:
    result = run("help", "fabric")
    assert result.returncode == 0
    assert "--flags" in result.stdout and "--waste" in result.stdout


def test_help_command_rejects_an_unknown_topic() -> None:
    result = run("help", "sparkle")
    assert result.returncode == 2
    assert "unknown command 'sparkle'" in result.stderr


def test_unknown_command_exits_2_with_guidance() -> None:
    result = run("sparkle")
    assert result.returncode == 2
    assert "unknown command" in result.stderr
    assert "length" in result.stderr


def test_missing_required_option_exits_2() -> None:
    result = run("length")
    assert result.returncode == 2
    assert "missing required option --span" in result.stderr
    assert "usage:" in result.stderr


def test_shell_split_measurement_gets_a_quoting_hint() -> None:
    result = run("length", "--span", "2yd", "3in", "--flag-width", "8in", "--gap", "4in")
    assert result.returncode == 2
    assert "unexpected argument(s): 3in" in result.stderr
    assert 'quote compound measurements' in result.stderr


def test_quoted_compound_measurement_is_accepted() -> None:
    result = run("length", "--span", "2yd 3in", "--flag-width", "8in", "--gap", "4in")
    assert result.returncode == 0
    assert "flags             6" in result.stdout
    assert "68 in" in result.stdout


def test_version_flag_exits_zero() -> None:
    result = run("--version")
    assert result.returncode == 0
    assert bf.VERSION in result.stdout


def test_percent_sign_is_accepted_for_waste() -> None:
    with_sign = run(
        "fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
        "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10%",
    )
    without_sign = run(
        "fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
        "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10",
    )
    assert with_sign.returncode == 0
    assert with_sign.stdout == without_sign.stdout


def test_reports_fit_an_eighty_column_terminal() -> None:
    commands = [
        ("length", "--span", "12ft", "--flag-width", "8in", "--gap", "4in",
         "--end-allowance", "6in"),
        ("length", "--span", "3m", "--flag-width", "20cm", "--gap", "10cm",
         "--end-allowance", "15cm", "--metric"),
        ("fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
         "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10"),
        ("fabric", "--flags", "12", "--flag-width", "8in", "--flag-height", "10in",
         "--seam", "0.5in", "--fabric-width", "44in", "--waste", "10", "--metric"),
        ("grommets", "--length", "12ft", "--spacing", "2ft", "--inset", "2in"),
        ("grommets", "--length", "3m", "--spacing", "50cm", "--inset", "5cm", "--metric"),
        ("--help",),
        ("length", "--help"),
        ("fabric", "--help"),
        ("grommets", "--help"),
        ("help",),
    ]
    for args in commands:
        result = run(*args)
        assert result.returncode == 0, args
        for line in result.stdout.splitlines():
            assert len(line) <= 80, (args, line)
