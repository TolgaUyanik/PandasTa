import numpy as np
import pandas as pd
import pytest

from pandas_ta import brar


@pytest.mark.parametrize("offset", [-2, 1])
def test_offset_shifts_each_ratio_once(offset):
    open_ = pd.Series([10., 12., 11., 13., 12., 14.])
    prices = open_, open_ + 2, open_ - 1, open_ + 0.5
    expected = brar(*prices, length=2).shift(offset)
    pd.testing.assert_frame_equal(brar(*prices, length=2, offset=offset), expected)


def test_gap_up_has_no_br_denominator():
    open_ = pd.Series(np.arange(60.) * 4 + 10)
    prices = open_, open_ + 2, open_ - 1, open_ + 1
    result = brar(*prices)
    assert result["BR_26"].isna().all()
    assert (result["AR_26"].iloc[25:] == 200).all()
    assert (brar(*prices, fillna=0)["BR_26"] == 0).all()
