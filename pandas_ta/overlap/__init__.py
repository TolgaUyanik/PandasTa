# -*- coding: utf-8 -*-
from .alma import alma
from .bpress import bpress
from .dema import dema
from .dema2 import dema2
from .dempivot import dempivot
from .ema import ema
from .ema2 import ema2
from .ema_align import ema_align
from .fwma import fwma
from .hilo import hilo
from .hl2 import hl2
from .hlc3 import hlc3
from .hma import hma
from .ht_trendline import ht_trendline
from .hwma import hwma
from .jma import jma
from .kalman_trend import kalman_trend
from .kama import kama
from .ichimoku import ichimoku
from .ichimoku_ml import ichimoku_ml
from .linreg import linreg
from .linreg_channel import linreg_channel
from .ma import ma
# A module importing pandas_ta.volatility.atr (iama did, until its removal on
# 2026-11-28) meets atr's own top-level `from
# pandas_ta.overlap import ma` resolves against THIS partially-built
# module while overlap/__init__.py is still executing (a circular
# self-import) -- placing this line before `ma` is bound above makes
# Python fall back to binding the SUBMODULE `pandas_ta.overlap.ma`
# instead of the function, breaking every caller of atr() fork-wide with
# `TypeError: 'module' object is not callable` (verified: moving this
# import above the `from .ma import ma` line reproduces the break across
# the whole suite, not just iama's own tests). This is a PRE-EXISTING
# fork hazard, not iama-specific: independently reproduced by hoisting
# the unrelated, already-present `.supertrend` import above `.ma`
# instead, with iama nowhere involved (TVPTA-6 candidate-12 Fletcher
# review, 2026-08-14) -- any overlap-package module that transitively
# imports atr()/ma() would trip this if placed above line 19.
# Must stay below the `ma` import.
from .elder_envelope import elder_envelope
from .ma_disparity import ma_disparity
from .mama import mama
from .mcgd import mcgd
from .midpoint import midpoint
from .mmar import mmar
from .midprice import midprice
from .nadaraya_watson_envelope import nadaraya_watson_envelope
from .ohlc4 import ohlc4
from .pwma import pwma
from .rainbow import rainbow
from .rma import rma
from .rma2 import rma2
from .sinwma import sinwma
from .sma import sma
from .ssf import ssf
from .supertrend import supertrend
from .supertrend2 import supertrend2
from .swma import swma
from .t3 import t3
from .t3_tv import t3_tv
from .tema import tema
from .tema2 import tema2
from .trima import trima
from .vidya import vidya
from .vwap import vwap
from .vwma import vwma
from .wcp import wcp
from .wilder_rma import wilder_rma
from .wma import wma
from .zlma import zlma
from .frama import frama
