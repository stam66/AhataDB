from decimal import ROUND_DOWN, localcontext

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ahatadb.money import allocate_minor, rate_amount


@pytest.mark.parametrize(
    "amount,rate,expected",
    [(1, 5000, 1), (199, 500, 10), (7, 0, 0), (7, 10000, 7), (101, 5000, 51)],
)
def test_half_up_minor_units(amount, rate, expected):
    with localcontext() as context:
        context.prec = 4
        context.rounding = ROUND_DOWN
        assert rate_amount(amount, rate) == expected


@given(amount=st.integers(0, 10**15), total=st.integers(1, 1000), data=st.data())
def test_partial_allocations_conserve_every_minor_unit(amount, total, data):
    cut = data.draw(st.integers(0, total))
    assert (
        allocate_minor(amount, cut, total) + allocate_minor(amount, total - cut, total, offset=cut)
    ) == amount


def test_residual_pennies_are_assigned_to_later_units():
    assert [allocate_minor(5, 1, 3, offset=i) for i in range(3)] == [1, 2, 2]


@pytest.mark.parametrize("args", [(-1, 100), (1, -1), (1, 10001), (True, 500), (1.2, 50)])
def test_invalid_rate_inputs(args):
    with pytest.raises(ValueError):
        rate_amount(*args)


@pytest.mark.parametrize("args", [(-1, 1, 2), (1, 3, 2), (1, -1, 2), (1, 0, 0), (True, 1, 2)])
def test_invalid_allocation_inputs(args):
    with pytest.raises(ValueError):
        allocate_minor(*args)
