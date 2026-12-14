import pytest

from sustaincheck.verification.numbers import find_quantities, numbers_agree


def _agree(claim, report):
    (c,), (r,) = find_quantities(claim), find_quantities(report)
    return numbers_agree(c, r, tolerance=0.01)


@pytest.mark.parametrize(
    ("claim", "report"),
    [
        ("83%", "82.75862068965517"),
        ("12,886 MWh", "12,886.625"),  # cut, not rounded
        ("3,135 tons", "3,135.57"),
        ("nearly 250,000 students", "249,831.0"),
        ("over 4 billion", "4,151,402,773.435988"),
        ("over 96%", "96.15"),
        ("over 90%", "96.15"),  # true, if modest
        ("under 1%", "0.20038642546173543"),
        ("about 0.2%", "0.20038642546173543"),
        ("53.98", "53.98"),
        ("in 2026", "2026"),
        ("0 tons", "0.0"),
    ],
)
def test_numbers_that_agree(claim, report):
    assert _agree(claim, report)


@pytest.mark.parametrize(
    ("claim", "report"),
    [
        ("20%", "0.20038642546173543"),  # the report's value is already a percentage
        ("more than 90%", "82.75862068965517"),
        ("about 25%", "18"),
        ("20%", "18"),
        ("100%", "99.5"),
        ("over 250,000", "249,831.0"),
        ("nearly 249,000", "249,831.0"),
        ("in 2024", "2026"),  # within 1%, but a year
        ("4 million", "4,151,402,773"),
        ("0 tons", "3"),
    ],
)
def test_numbers_that_do_not(claim, report):
    assert not _agree(claim, report)


def test_find_quantities_reads_scale_and_skips_formulas():
    got = find_quantities("CO2 fell 1.2 million tons, or 5 percent")
    assert [q.value for q in got] == [1_200_000, 5]
