# -*- coding: utf-8 -*-
from dataclasses import dataclass, field
from multiprocessing import cpu_count, Pool
from time import perf_counter
from typing import List, Tuple

import pandas as pd
from numpy import log10 as npLog10
from numpy import ndarray as npNdarray
from pandas.core.base import PandasObject

from pandas_ta import Category, version
from pandas_ta.candles import *
from pandas_ta.cycles import *
from pandas_ta.momentum import *
from pandas_ta.overlap import *
from pandas_ta.performance import *
from pandas_ta.statistics import *
from pandas_ta.trend import *
from pandas_ta.volatility import *
from pandas_ta.volume import *
from pandas_ta.utils import *


df = pd.DataFrame()

# Strategy DataClass
@dataclass
class Strategy:
    """Strategy DataClass
    A way to name and group your favorite indicators

    Args:
        name (str): Some short memorable string.  Note: Case-insensitive "All" is reserved.
        ta (list of dicts): A list of dicts containing keyword arguments where "kind" is the indicator.
        description (str): A more detailed description of what the Strategy tries to capture. Default: None
        created (str): At datetime string of when it was created. Default: Automatically generated. *Subject to change*

    Example TA:
    ta = [
        {"kind": "sma", "length": 200},
        {"kind": "sma", "close": "volume", "length": 50},
        {"kind": "bbands", "length": 20},
        {"kind": "rsi"},
        {"kind": "macd", "fast": 8, "slow": 21},
        {"kind": "sma", "close": "volume", "length": 20, "prefix": "VOLUME"},
    ]
    """

    name: str  # = None # Required.
    ta: List = field(default_factory=list)  # Required.
    # Helpful. More descriptive version or notes or w/e.
    description: str = "TA Description"
    # Optional. Gets Exchange Time and Local Time execution time
    created: str = get_time(to_string=True)

    def __post_init__(self):
        has_name = True
        is_ta = False
        required_args = ["[X] Strategy requires the following argument(s):"]

        name_is_str = isinstance(self.name, str)
        ta_is_list = isinstance(self.ta, list)

        if self.name is None or not name_is_str:
            required_args.append(' - name. Must be a string. Example: "My TA". Note: "all" is reserved.')
            has_name != has_name

        if self.ta is None:
            self.ta = None
        elif self.ta is not None and ta_is_list and self.total_ta() > 0:
            # Check that all elements of the list are dicts.
            # Does not check if the dicts values are valid indicator kwargs
            # User must check indicator documentation for all indicators args.
            is_ta = all([isinstance(_, dict) and len(_.keys()) > 0 for _ in self.ta])
        else:
            s = " - ta. Format is a list of dicts. Example: [{'kind': 'sma', 'length': 10}]"
            s += "\n       Check the indicator for the correct arguments if you receive this error."
            required_args.append(s)

        if len(required_args) > 1:
            [print(_) for _ in required_args]
            return None

    def total_ta(self):
        return len(self.ta) if self.ta is not None else 0


# All Default Strategy
AllStrategy = Strategy(
    name="All",
    description="All the indicators with their default settings. Pandas TA default.",
    ta=None,
)

# Default (Example) Strategy.
CommonStrategy = Strategy(
    name="Common Price and Volume SMAs",
    description="Common Price SMAs: 10, 20, 50, 200 and Volume SMA: 20.",
    ta=[
        {"kind": "sma", "length": 10},
        {"kind": "sma", "length": 20},
        {"kind": "sma", "length": 50},
        {"kind": "sma", "length": 200},
        {"kind": "sma", "close": "volume", "length": 20, "prefix": "VOL"}
    ]
)


# Base Class for extending a Pandas DataFrame
class BasePandasObject(PandasObject):
    """Simple PandasObject Extension

    Ensures the DataFrame is not empty and has columns.
    It would be a sad Panda otherwise.

    Args:
        df (pd.DataFrame): Extends Pandas DataFrame
    """

    def __init__(self, df, **kwargs):
        if df.empty: return
        if len(df.columns) > 0:
            common_names = {
                "Date": "date",
                "Time": "time",
                "Timestamp": "timestamp",
                "Datetime": "datetime",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Adj Close": "adj_close",
                "Volume": "volume",
                "Dividends": "dividends",
                "Stock Splits": "split",
            }
            # Preemptively drop the rows that are all NaNs
            # Might need to be moved to AnalysisIndicators.__call__() to be
            #   toggleable via kwargs.
            # df.dropna(axis=0, inplace=True)
            # Preemptively rename columns to lowercase
            df.rename(columns=common_names, errors="ignore", inplace=True)

            # Preemptively lowercase the index
            index_name = df.index.name
            if index_name is not None:
                df.index.rename(index_name.lower(), inplace=True)

            self._df = df
        else:
            raise AttributeError(f"[X] No columns!")

    def __call__(self, kind, *args, **kwargs):
        raise NotImplementedError()


# Pandas TA - DataFrame Analysis Indicators
@pd.api.extensions.register_dataframe_accessor("ta")
class AnalysisIndicators(BasePandasObject):
    """
    This Pandas Extension is named 'ta' for Technical Analysis. In other words,
    it is a Numerical Time Series Feature Generator where the Time Series data
    is biased towards Financial Market data; typical data includes columns
    named :"open", "high", "low", "close", "volume".

    This TA Library hopefully allows you to apply familiar and unique Technical
    Analysis Indicators easily with the DataFrame Extension named 'ta'. Even
    though 'ta' is a Pandas DataFrame Extension, you can still call Technical
    Analysis indicators individually if you are more comfortable with that
    approach or it allows you to easily and automatically apply the indicators
    with the strategy method. See: help(ta.strategy).

    By default, the 'ta' extension uses lower case column names: open, high,
    low, close, and volume. You can override the defaults by providing the it's
    replacement name when calling the indicator. For example, to call the
    indicator hl2().

    With 'default' columns: open, high, low, close, and volume.
    >>> df.ta.hl2()
    >>> df.ta(kind="hl2")

    With DataFrame columns: Open, High, Low, Close, and Volume.
    >>> df.ta.hl2(high="High", low="Low")
    >>> df.ta(kind="hl2", high="High", low="Low")

    If you do not want to use a DataFrame Extension, just call it normally.
    >>> sma10 = ta.sma(df["Close"]) # Default length=10
    >>> sma50 = ta.sma(df["Close"], length=50)
    >>> ichimoku, span = ta.ichimoku(df["High"], df["Low"], df["Close"])

    Args:
        kind (str, optional): Default: None. Kind is the 'name' of the indicator.
            It converts kind to lowercase before calling.
        timed (bool, optional): Default: False. Curious about the execution
            speed?
        kwargs: Extension specific modifiers.
            append (bool, optional): Default: False. When True, it appends the
            resultant column(s) to the DataFrame.

    Returns:
        Most Indicators will return a Pandas Series. Others like MACD, BBANDS,
        KC, et al will return a Pandas DataFrame. Ichimoku on the other hand
        will return two DataFrames, the Ichimoku DataFrame for the known period
        and a Span DataFrame for the future of the Span values.

    Let's get started!

    1. Loading the 'ta' module:
    >>> import pandas as pd
    >>> import ta as ta

    2. Load some data:
    >>> df = pd.read_csv("AAPL.csv", index_col="date", parse_dates=True)

    3. Help!
    3a. General Help:
    >>> help(df.ta)
    >>> df.ta()
    3b. Indicator Help:
    >>> help(ta.apo)
    3c. Indicator Extension Help:
    >>> help(df.ta.apo)

    4. Ways of calling an indicator.
    4a. Standard: Calling just the APO indicator without "ta" DataFrame extension.
    >>> ta.apo(df["close"])
    4b. DataFrame Extension: Calling just the APO indicator with "ta" DataFrame extension.
    >>> df.ta.apo()
    4c. DataFrame Extension (kind): Calling APO using 'kind'
    >>> df.ta(kind="apo")
    4d. Strategy:
    >>> df.ta.strategy("All") # Default
    >>> df.ta.strategy(ta.Strategy("My Strat", ta=[{"kind": "apo"}])) # Custom

    5. Working with kwargs
    5a. Append the result to the working df.
    >>> df.ta.apo(append=True)
    5b. Timing an indicator.
    >>> apo = df.ta(kind="apo", timed=True)
    >>> print(apo.timed)
    """

    _adjusted = None
    _cores = cpu_count()
    _df = DataFrame()
    _exchange = "NYSE"
    _time_range = "years"
    _last_run = get_time(_exchange, to_string=True)

    # def __init__(self, pandas_obj):
    #     # self._validate(pandas_obj)
    #     self._df = pandas_obj
    #     self._last_run = get_time(self._exchange, to_string=True)

    # @staticmethod
    # def _validate(df: Tuple[pd.DataFrame, pd.Series]):
    #     if isinstance(df, pd.Series) or isinstance(df, pd.DataFrame):
    #         raise AttributeError("[X] Must be either a Pandas Series or DataFrame.")

    # DataFrame Behavioral Methods
    def __call__(
            self, kind: str = None,
            timed: bool = False, version: bool = False, **kwargs
        ):
        if version: print(f"Pandas TA - Technical Analysis Indicators - v{self.version}")
        try:
            if isinstance(kind, str):
                kind = kind.lower()
                fn = getattr(self, kind)

                if timed:
                    stime = perf_counter()

                # Run the indicator
                result = fn(**kwargs)  # = getattr(self, kind)(**kwargs)
                self._last_run = get_time(self.exchange, to_string=True) # Save when it completed it's run

                if timed:
                    result.timed = final_time(stime)
                    print(f"[+] {kind}: {result.timed}")

                return result
            else:
                self.help()

        except BaseException:
            pass

    # Public Get/Set DataFrame Properties
    @property
    def adjusted(self) -> str:
        """property: df.ta.adjusted"""
        return self._adjusted

    @adjusted.setter
    def adjusted(self, value: str) -> None:
        """property: df.ta.adjusted = 'adj_close'"""
        if value is not None and isinstance(value, str):
            self._adjusted = value
        else:
            self._adjusted = None

    @property
    def cores(self) -> str:
        """Returns the categories."""
        return self._cores

    @cores.setter
    def cores(self, value: int) -> None:
        """property: df.ta.cores = integer"""
        cpus = cpu_count()
        if value is not None and isinstance(value, int):
            self._cores = int(value) if 0 <= value <= cpus else cpus
        else:
            self._cores = cpus

    @property
    def exchange(self) -> str:
        """Returns the current Exchange. Default: "NYSE"."""
        return self._exchange

    @exchange.setter
    def exchange(self, value: str) -> None:
        """property: df.ta.exchange = "LSE" """
        if value is not None and isinstance(value, str) and value in EXCHANGE_TZ.keys():
            self._exchange = value

    @property
    def last_run(self) -> str:
        """Returns the time when the DataFrame was last run."""
        return self._last_run

    # Public Get DataFrame Properties
    @property
    def categories(self) -> str:
        """Returns the categories."""
        return list(Category.keys())

    @property
    def datetime_ordered(self) -> bool:
        """Returns True if the index is a datetime and ordered."""
        hasdf = hasattr(self, "_df")
        if hasdf:
            return is_datetime_ordered(self._df)
        return hasdf

    @property
    def reverse(self) -> pd.DataFrame:
        """Reverses the DataFrame. Simply: df.iloc[::-1]"""
        return self._df.iloc[::-1]

    @property
    def time_range(self) -> float:
        """Returns the time ranges of the DataFrame as a float. Default is in "years". help(ta.toal_time)"""
        return total_time(self._df, self._time_range)

    @time_range.setter
    def time_range(self, value: str) -> None:
        """property: df.ta.time_range = "years" (Default)"""
        if value is not None and isinstance(value, str):
            self._time_range = value
        else:
            self._time_range = "years"

    @property
    def to_utc(self) -> None:
        """Sets the DataFrame index to UTC format"""
        self._df = to_utc(self._df)

    @property
    def version(self) -> str:
        """Returns the version."""
        return version

    # Private DataFrame Methods
    def _add_prefix_suffix(self, result=None, **kwargs) -> None:
        """Add prefix and/or suffix to the result columns"""
        if result is None:
            return
        else:
            prefix = suffix = ""
            delimiter = kwargs.setdefault("delimiter", "_")

            if "prefix" in kwargs:
                prefix = f"{kwargs['prefix']}{delimiter}"
            if "suffix" in kwargs:
                suffix = f"{delimiter}{kwargs['suffix']}"

            if isinstance(result, pd.Series):
                result.name = prefix + result.name + suffix
            else:
                result.columns = [prefix + column + suffix for column in result.columns]

    def _append(self, result=None, **kwargs) -> None:
        """Appends a Pandas Series or DataFrame columns to self._df."""
        if "append" in kwargs and kwargs["append"]:
            df = self._df
            if df is None or result is None: return
            else:
                if isinstance(result, pd.DataFrame):
                    # If specified in kwargs, rename the columns.
                    # If not, use the default names.
                    if "col_names" in kwargs and isinstance(kwargs["col_names"], tuple):
                        if len(kwargs["col_names"]) >= len(result.columns):
                            for col, ind_name in zip(result.columns, kwargs["col_names"]):
                                df[ind_name] = result.loc[:, col]
                        else:
                            print(f"Not enough col_names were specified : got {len(kwargs['col_names'])}, expected {len(result.columns)}.")
                            return
                    else:
                        for i, column in enumerate(result.columns):
                            df[column] = result.iloc[:, i]
                else:
                    ind_name = (
                        kwargs["col_names"][0] if "col_names" in kwargs and
                        isinstance(kwargs["col_names"], tuple) else result.name
                    )
                    df[ind_name] = result

    def _check_na_columns(self, stdout: bool = True):
        """Returns the columns in which all it's values are na."""
        return [x for x in self._df.columns if all(self._df[x].isna())]

    def _get_column(self, series):
        """Attempts to get the correct series or 'column' and return it."""
        df = self._df
        if df is None: return

        # Explicitly passing a pd.Series to override default.
        if isinstance(series, pd.Series):
            return series
        # Apply default if no series nor a default.
        elif series is None:
            return df[self.adjusted] if self.adjusted is not None else None
        # Ok.  So it's a str.
        elif isinstance(series, str):
            # Return the df column since it's in there.
            if series in df.columns:
                return df[series]
            else:
                # Attempt to match the 'series' because it was likely
                # misspelled.
                matches = df.columns.str.match(series, case=False)
                match = [i for i, x in enumerate(matches) if x]
                # If found, awesome.  Return it or return the 'series'.
                cols = ", ".join(list(df.columns))
                NOT_FOUND = f"[X] Ooops!!!: It's {series not in df.columns}, the series '{series}' was not found in {cols}"
                return df.iloc[:, match[0]] if len(match) else print(NOT_FOUND)

    def _indicators_by_category(self, name: str) -> list:
        """Returns indicators by Categorical name: a COPY, because `strategy()` removes its
        exclusions from the returned list, and on the shared list that deleted them from
        `Category` for the rest of the process (#331)."""
        return list(Category[name]) if name in self.categories else None

    def _mp_worker(self, arguments: tuple):
        """Multiprocessing Worker to handle different Methods."""
        method, args, kwargs = arguments

        if method != "ichimoku":
            return getattr(self, method)(*args, **kwargs)
        else:
            return getattr(self, method)(*args, **kwargs)[0]

    def _post_process(self, result, **kwargs) -> Tuple[pd.Series, pd.DataFrame]:
        """Applies any additional modifications to the DataFrame
        * Applies prefixes and/or suffixes
        * Appends the result to main DataFrame
        """
        verbose = kwargs.pop("verbose", False)
        if not isinstance(result, (pd.Series, pd.DataFrame)):
            if verbose:
                print(f"[X] Oops! The result was not a Series or DataFrame.")
            return self._df
        else:
            # Append only specific columns to the dataframe (via
            # 'col_numbers':(0,1,3) for example)
            result = (result.iloc[:, [int(n) for n in kwargs["col_numbers"]]]
                      if isinstance(result, pd.DataFrame) and
                      "col_numbers" in kwargs and
                      kwargs["col_numbers"] is not None else result)
            # Add prefix/suffix and append to the dataframe
            self._add_prefix_suffix(result=result, **kwargs)
            self._append(result=result, **kwargs)
        return result

    def _strategy_mode(self, *args) -> tuple:
        """Helper method to determine the mode and name of the strategy. Returns tuple: (name:str, mode:dict)"""
        name = "All"
        mode = {"all": False, "category": False, "custom": False}

        if len(args) == 0:
            mode["all"] = True
        else:
            if isinstance(args[0], str):
                if args[0].lower() == "all":
                    name, mode["all"] = name, True
                if args[0].lower() in self.categories:
                    name, mode["category"] = args[0], True

            if isinstance(args[0], Strategy):
                strategy_ = args[0]
                if strategy_.ta is None or strategy_.name.lower() == "all":
                    name, mode["all"] = name, True
                elif strategy_.name.lower() in self.categories:
                    name, mode["category"] = strategy_.name, True
                else:
                    name, mode["custom"] = strategy_.name, True

        return name, mode

    # Public DataFrame Methods
    def constants(self, append: bool, values: list):
        """Constants

        Add or remove constants to the DataFrame easily with Numpy's arrays or
        lists. Useful when you need easily accessible horizontal lines for
        charting.

        Add constant '1' to the DataFrame
        >>> df.ta.constants(True, [1])
        Remove constant '1' to the DataFrame
        >>> df.ta.constants(False, [1])

        Adding constants for charting
        >>> import numpy as np
        >>> chart_lines = np.append(np.arange(-4, 5, 1), np.arange(-100, 110, 10))
        >>> df.ta.constants(True, chart_lines)
        Removing some constants from the DataFrame
        >>> df.ta.constants(False, np.array([-60, -40, 40, 60]))

        Args:
            append (bool): If True, appends a Numpy range of constants to the
                working DataFrame.  If False, it removes the constant range from
                the working DataFrame. Default: None.

        Returns:
            Returns the appended constants
            Returns nothing to the user.  Either adds or removes constant ranges
            from the working DataFrame.
        """
        if isinstance(values, npNdarray) or isinstance(values, list):
            if append:
                for x in values:
                    self._df[f"{x}"] = x
                return self._df[self._df.columns[-len(values):]]
            else:
                for x in values:
                    del self._df[f"{x}"]

    def indicators(self, **kwargs):
        """List of Indicators

        kwargs:
            as_list (bool, optional): When True, it returns a list of the
                indicators. Default: False.
            exclude (list, optional): The passed in list will be excluded
                from the indicators list. Default: None.

        Returns:
            Prints the list of indicators. If as_list=True, then a list.
        """
        as_list = kwargs.setdefault("as_list", False)
        # Public non-indicator methods
        helper_methods = ["constants", "indicators", "strategy"]
        # Public df.ta.properties
        ta_properties = [
            "adjusted",
            "categories",
            "cores",
            "datetime_ordered",
            "exchange",
            "last_run",
            "reverse",
            "ticker",
            "time_range",
            "to_utc",
            "version",
        ]

        # Public non-indicator methods
        ta_indicators = list((x for x in dir(pd.DataFrame().ta) if not x.startswith("_") and not x.endswith("_")))

        # Add Pandas TA methods and properties to be removed
        removed = helper_methods + ta_properties

        # Add user excluded methods to be removed
        user_excluded = kwargs.setdefault("exclude", [])
        if isinstance(user_excluded, list) and len(user_excluded) > 0:
            removed += user_excluded

        # Remove the unwanted indicators
        [ta_indicators.remove(x) for x in removed]

        # If as a list, immediately return
        if as_list:
            return ta_indicators

        total_indicators = len(ta_indicators)
        header = f"Pandas TA - Technical Analysis Indicators - v{self.version}"
        s = f"{header}\nTotal Indicators: {total_indicators}\n"
        if total_indicators > 0:
            print(f"{s}Abbreviations:\n    {', '.join(ta_indicators)}")
        else:
            print(s)

    def strategy(self, *args, **kwargs):
        """Strategy Method

        An experimental method that by default runs all applicable indicators.
        Future implementations will allow more specific indicator generation
        with possibly as json, yaml config file or an sqlite3 table.


        Kwargs:
            chunksize (bool): Adjust the chunksize for the Multiprocessing Pool.
                Default: Number of cores of the OS
            exclude (list): List of indicator names to exclude. Some are
                excluded by default for various reasons; they require additional
                sources, performance (td_seq), not a ohlcv chart (vp) etc.
            name (str): Select all indicators or indicators by
                Category such as: "candles", "cycles", "momentum", "overlap",
                "performance", "statistics", "trend", "volatility", "volume", or
                "all". Default: "all"
            ordered (bool): Whether to run "all" in order. Default: True
            timed (bool): Show the process time of the strategy().
                Default: False
            verbose (bool): Provide some additional insight on the progress of
                the strategy() execution. Default: False
        """
        # cpus = cpu_count()
        # Ensure indicators are appended to the DataFrame
        kwargs["append"] = True
        all_ordered = kwargs.pop("ordered", True)
        mp_chunksize = kwargs.pop("chunksize", self.cores)

        # Initialize
        initial_column_count = len(self._df.columns)
        excluded = [
            "above",
            "above_value",
            "below",
            "below_value",
            "cross",
            "cross_value",
            # "data", # reserved
            "long_run",
            "short_run",
            "trend_return",
            "td_seq", # Performance exclusion
            "vp",
            # Both REQUIRE a second (lower-timeframe) frame, which a sweep
            # cannot supply. Removing them from `Category` was not sufficient:
            # `strategy("all")` enumerates ACCESSOR methods, so they still ran
            # and took the whole multiprocessing path down with a ValueError.
            # `vp` sits here for the same class of reason.
            "up_and_down_volume",
            "volume_delta",
            # `beta` needs a BENCHMARK series a single-frame sweep cannot
            # supply. It is absent from `Category` for the same reason; this
            # entry is what stops `strategy("all")`, which enumerates
            # ACCESSORS, from running it against a placeholder.
            "beta",
            # TALIB-1 Gate E reverts. Both emit only TA-Lib's raw PRICE LEVELS
            # now: their scale-free companions were built, measured and
            # deleted (`HT_TRENDLINE_DIST` rho +0.9576 vs `bias`; `MAMAd`
            # +0.9148 vs `NWE_MID_200_8.0_8.0`; `MAMAf` +0.9408 vs
            # `QQE_RSIMA`). They stay callable so the ports are not lost and
            # Gate A stays reproducible, but a price level must never reach
            # the miner, so the sweep skips them. See
            # `docs/TalibPortsMeasured.md`.
            "ht_trendline",
            "mama",
            # `sarext` joined them on the STAGE 4 measurement, not the main
            # grid: its `SAREXTs` flag read +0.8393 against the numeric
            # comparators (a disclose) and +0.9598 against `PSAR_Signal`,
            # which `select_dtypes` drops because it holds the strings
            # "Bullish"/"Bearish". The engine already has this flag.
            "sarext",
        ]

        # Get the Strategy Name and mode
        name, mode = self._strategy_mode(*args)

        # If All or a Category, exclude user list if any
        user_excluded = kwargs.pop("exclude", [])
        if mode["all"] or mode["category"]:
            excluded += user_excluded

        # Collect the indicators, remove excluded or include kwarg["append"]
        if mode["category"]:
            ta = self._indicators_by_category(name.lower())
            [ta.remove(x) for x in excluded if x in ta]
        elif mode["custom"]:
            ta = args[0].ta
            for kwds in ta:
                kwds["append"] = True
        elif mode["all"]:
            ta = self.indicators(as_list=True, exclude=excluded)
        else:
            print(f"[X] Not an available strategy.")
            return None

        # Remove Custom indicators with "length" keyword when larger than the DataFrame
        # Possible to have other indicator main window lengths to be included
        removal = []
        for kwds in ta:
            _ = False
            if "length" in kwds and kwds["length"] > self._df.shape[0]: _ = True
            if _: removal.append(kwds)
        if len(removal) > 0: [ta.remove(x) for x in removal]

        verbose = kwargs.pop("verbose", False)
        if verbose:
            print(f"[+] Strategy: {name}\n[i] Indicator arguments: {kwargs}")
            if mode["all"] or mode["category"]:
                excluded_str = ", ".join(excluded)
                print(f"[i] Excluded[{len(excluded)}]: {excluded_str}")

        timed = kwargs.pop("timed", False)
        results = []
        use_multiprocessing = True if self.cores > 0 else False
        has_col_names = False

        if timed:
            stime = perf_counter()

        if use_multiprocessing and mode["custom"]:
            # Determine if the Custom Model has 'col_names' parameter
            has_col_names = (True if len([
                True for x in ta
                if "col_names" in x and isinstance(x["col_names"], tuple)
            ]) else False)

            if has_col_names:
                use_multiprocessing = False

        if use_multiprocessing:
            _total_ta = len(ta)
            pool = Pool(self.cores)
            # Some magic to optimize chunksize for speed based on total ta indicators
            _chunksize = mp_chunksize - 1 if mp_chunksize > _total_ta else int(npLog10(_total_ta)) + 1
            if verbose:
                print(f"[i] Multiprocessing {_total_ta} indicators with {_chunksize} chunks and {self.cores}/{cpu_count()} cpus.")

            results = None
            if mode["custom"]:
                # Create a list of all the custom indicators into a list
                custom_ta = [(
                    ind["kind"],
                    ind["params"] if "params" in ind and isinstance(ind["params"], tuple) else (),
                    {**ind, **kwargs},
                ) for ind in ta]
                # Custom multiprocessing pool. Must be ordered for Chained Strategies
                # May fix this to cpus if Chaining/Composition if it remains
                results = pool.imap(self._mp_worker, custom_ta, _chunksize)
            else:
                default_ta = [(ind, tuple(), kwargs) for ind in ta]
                # All and Categorical multiprocessing pool.
                if all_ordered:
                    results = pool.imap(self._mp_worker, default_ta, _chunksize) # Order over Speed
                else:
                    results = pool.imap_unordered(self._mp_worker, default_ta, _chunksize) # Speed over Order
            if results is None:
                print(f"[X] ta.strategy('{name}') has no results.")
                return

            pool.close()
            pool.join()
            self._last_run = get_time(self.exchange, to_string=True)

        else:
            # Without multiprocessing:
            if verbose:
                if has_col_names:
                    print(f"[i] No mulitproccessing support for 'col_names' option.")
                else:
                    print(f"[i] No mulitproccessing (cores = 0).")

            if mode["custom"]:
                for ind in ta:
                    params = ind["params"] if "params" in ind and isinstance(ind["params"], tuple) else tuple()
                    getattr(self, ind["kind"])(*params, **{**ind, **kwargs})
            else:
                for ind in ta:
                    getattr(self, ind)(*tuple(), **kwargs)

        # Apply prefixes/suffixes and appends indicator results to the
        # DataFrame
        [self._post_process(r, **kwargs) for r in results]

        if verbose:
            print(f"[i] Total indicators: {len(ta)}")
            print(f"[i] Columns added: {len(self._df.columns) - initial_column_count}")
            print(f"[i] Last Run: {self._last_run}")
        if timed:
            print(f"[i] Runtime: {final_time(stime)}")

    def ticker(self, ticker: str, **kwargs):
        """ticker

        This method downloads Historical Data if the package yfinance is installed.
        Additionally it can run a ta.Strategy; Builtin or Custom. It returns a
        DataFrame if there the DataFrame is not empty, otherwise it exits. For
        additional yfinance arguments, use help(ta.yf).

        Historical Data
        >>> df = df.ta.ticker("aapl")
        More specifically
        >>> df = df.ta.ticker("aapl", period="max", interval="1d", kind=None)

        Changing the period of Historical Data
        Period is used instead of start/end
        >>> df = df.ta.ticker("aapl", period="1y")

        Changing the period and interval of Historical Data
        Retrieves the past year in weeks
        >>> df = df.ta.ticker("aapl", period="1y", interval="1wk")
        Retrieves the past month in hours
        >>> df = df.ta.ticker("aapl", period="1mo", interval="1h")

        Show everything
        >>> df = df.ta.ticker("aapl", kind="all")

        Args:
            ticker (str): Any string for a ticker you would use with yfinance.
                Default: "SPY"
        Kwargs:
            kind (str): Options see above. Default: "history"
            ds (str): Data Source to use. Default: "yahoo"
            strategy (str | ta.Strategy): Which strategy to apply after
                downloading chart history. Default: None

            See help(ta.yf) for additional kwargs

        Returns:
            Exits if the DataFrame is empty or None
            Otherwise it returns a DataFrame
        """
        ds = kwargs.pop("ds", "yahoo")
        strategy = kwargs.pop("strategy", None)

        # Fetch the Data
        ds = ds.lower() is not None and isinstance(ds, str)
        # df = av(ticker, **kwargs) if ds and ds == "av" else yf(ticker, **kwargs)
        df = yf(ticker, **kwargs)

        if df is None: return
        elif df.empty:
            print(f"[X] DataFrame is empty: {df.shape}")
            return
        else:
            if kwargs.pop("lc_input", False):
                df.index.name = df.index.name.lower()
                df.columns = df.columns.str.lower()
            self._df = df

        if strategy is not None: self.strategy(strategy, **kwargs)
        return df


    # Public DataFrame Methods: Indicators and Utilities
    # Candles
    def cdl_doji(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cdl_doji(open_=open_, high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cdl_inside(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cdl_inside(open_=open_, high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cdl_pattern(self, name="all", scalar=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cdl_pattern(open_=open_, high=high, low=low, close=close, name=name, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cdl_z(self, length=None, full=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cdl_z(open_=open_, high=high, low=low, close=close, length=length, full=full, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def clv_abs(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = clv_abs(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ha(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ha(open_=open_, high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ovlp(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = ovlp(high=high, low=low, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_gap_fill(self, min_gap=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_gap_fill(open_=open_, high=high, low=low, close=close, min_gap=min_gap, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_horseshoe(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_horseshoe(open_=open_, high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_outside_bar(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = rd_outside_bar(high=high, low=low, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_uwick_atr(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_uwick_atr(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_wick_pressure_10(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_wick_pressure_10(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def b3_outside_pivot3(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = b3_outside_pivot3(high=high, low=low, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def shockstate(self, k=None, zone=None, atr_length=None, atr_lag=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = shockstate(high=high, low=low, close=close, k=k, zone=zone,
                             atr_length=atr_length, atr_lag=atr_lag, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Cycles
    def correlation_cycle(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = correlation_cycle(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dsp(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = dsp(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ebsw(self, close=None, length=None, bars=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ebsw(close=close, length=length, bars=bars, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_dcperiod(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_dcperiod(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_dcphase(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_dcphase(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_phasor(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_phasor(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_sine(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_sine(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_trendmode(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_trendmode(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def msw_lead(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = msw_lead(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def msw_sine(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = msw_sine(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def zcperiod(self, alpha=None, warmup=None, period_min=None, period_max=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = zcperiod(close=close, alpha=alpha, warmup=warmup, period_min=period_min,
                          period_max=period_max, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Momentum
    def a101_007(self, adv_length=None, delta_length=None, ts_rank_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_007(close=close, volume=volume, adv_length=adv_length,
                           delta_length=delta_length, ts_rank_length=ts_rank_length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_021(self, length=None, fast_length=None, adv_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_021(close=close, volume=volume, length=length,
                           fast_length=fast_length, adv_length=adv_length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_023(self, length=None, delta_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = a101_023(high=high, close=close, length=length,
                           delta_length=delta_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_043(self, adv_length=None, vol_rank_length=None, delta_length=None,
                 rev_rank_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_043(close=close, volume=volume, adv_length=adv_length,
                           vol_rank_length=vol_rank_length, delta_length=delta_length,
                           rev_rank_length=rev_rank_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_046(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = a101_046(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_048(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = a101_048(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_053(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = a101_053(high=high, low=low, close=close, length=length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ao(self, fast=None, slow=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = ao(high=high, low=low, fast=fast, slow=slow, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def apo(self, fast=None, slow=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = apo(close=close, fast=fast, slow=slow, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bias(self, length=None, mamode=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = bias(close=close, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bop(self, percentage=False, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = bop(open_=open_, high=high, low=low, close=close, percentage=percentage, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def brar(self, length=None, scalar=None, drift=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = brar(open_=open_, high=high, low=low, close=close, length=length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cci(self, length=None, c=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cci(high=high, low=low, close=close, length=length, c=c, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cdvo(self, atr_length=None, smooth=None, rank_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cdvo(high=high, low=low, close=close, atr_length=atr_length, smooth=smooth, rank_length=rank_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cfo(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = cfo(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cg(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = cg(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cmo(self, length=None, scalar=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = cmo(close=close, length=length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def coppock(self, length=None, fast=None, slow=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = coppock(close=close, length=length, fast=fast, slow=slow, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def crsi(self, streak_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = crsi(close=close, streak_length=streak_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cti(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = cti(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dm(self, length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = dm(high=high, low=low, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def er(self, length=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = er(close=close, length=length, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def eri(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = eri(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ewmac(self, vol_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ewmac(close=close, vol_length=vol_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fisher(self, length=None, signal=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = fisher(high=high, low=low, length=length, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_002(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_002(high=high, low=low, close=close, length=length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_003(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_003(high=high, low=low, close=close, length=length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_022(self, bias_length=None, delay_length=None, smooth_length=None,
                 smooth_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_022(close=close, bias_length=bias_length,
                           delay_length=delay_length,
                           smooth_length=smooth_length,
                           smooth_weight=smooth_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_093(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_093(open_=open_, low=low, close=close, length=length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_129(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_129(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_146(self, smooth1_length=None, smooth1_weight=None, mean_length=None,
                 smooth2_length=None, smooth2_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_146(close=close, smooth1_length=smooth1_length, smooth1_weight=smooth1_weight,
                           mean_length=mean_length, smooth2_length=smooth2_length,
                           smooth2_weight=smooth2_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_152(self, delay_length=None, smooth1_length=None, smooth1_weight=None,
                 fast_length=None, slow_length=None, smooth2_length=None,
                 smooth2_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_152(close=close, delay_length=delay_length,
                           smooth1_length=smooth1_length, smooth1_weight=smooth1_weight,
                           fast_length=fast_length, slow_length=slow_length,
                           smooth2_length=smooth2_length, smooth2_weight=smooth2_weight,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_167(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_167(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_169(self, smooth1_length=None, smooth1_weight=None, fast_length=None,
                 slow_length=None, smooth2_length=None, smooth2_weight=None,
                 offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_169(close=close, smooth1_length=smooth1_length,
                           smooth1_weight=smooth1_weight, fast_length=fast_length,
                           slow_length=slow_length, smooth2_length=smooth2_length,
                           smooth2_weight=smooth2_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_187(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_187(open_=open_, high=high, close=close, length=length,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def gapm(self, length=None, signal=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = gapm(open_=open_, close=close, length=length, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def imi(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = imi(open_=open_, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def inertia(self, length=None, rvi_length=None, scalar=None, refined=None, thirds=None, mamode=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        if refined is not None or thirds is not None:
            high = self._get_column(kwargs.pop("high", "high"))
            low = self._get_column(kwargs.pop("low", "low"))
            result = inertia(close=close, high=high, low=low, length=length, rvi_length=rvi_length, scalar=scalar, refined=refined, thirds=thirds, mamode=mamode, drift=drift, offset=offset, **kwargs)
        else:
            result = inertia(close=close, length=length, rvi_length=rvi_length, scalar=scalar, refined=refined, thirds=thirds, mamode=mamode, drift=drift, offset=offset, **kwargs)

        return self._post_process(result, **kwargs)

    def j_acosc(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_acosc(high=high, low=low, close=close, offset=offset,
                         **kwargs)
        return self._post_process(result, **kwargs)

    def j_gator(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_gator(high=high, low=low, close=close, offset=offset,
                         **kwargs)
        return self._post_process(result, **kwargs)

    def j_wae(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_wae(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kalman_rsi(self, length=None, process_noise=None, measurement_noise=None, initial_error=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kalman_rsi(close=close, length=length, process_noise=process_noise, measurement_noise=measurement_noise, initial_error=initial_error, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kdj(self, length=None, signal=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = kdj(high=high, low=low, close=close, length=length, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kst(self, roc1=None, roc2=None, roc3=None, roc4=None, sma1=None, sma2=None, sma3=None, sma4=None, signal=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kst(close=close, roc1=roc1, roc2=roc2, roc3=roc3, roc4=roc4, sma1=sma1, sma2=sma2, sma3=sma3, sma4=sma4, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lean_momersion_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lean_momersion_20(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def lrsi(self, length=None, gamma=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lrsi(close=close, length=length, gamma=gamma, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def macd(self, fast=None, slow=None, signal=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = macd(close=close, fast=fast, slow=slow, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def macd_area_divergence(self, fast_len=None, mid_len=None, slow_len=None, macd_fast=None, macd_slow=None, macd_signal=None, shrink=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = macd_area_divergence(high=high, low=low, close=close, fast_len=fast_len, mid_len=mid_len, slow_len=slow_len, macd_fast=macd_fast, macd_slow=macd_slow, macd_signal=macd_signal, shrink=shrink, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def macdhdiv(self, fast=None, slow=None, signal=None, min_gap=None, max_gap=None,
                 max_depth=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = macdhdiv(high=high, low=low, close=close, fast=fast, slow=slow, signal=signal,
                           min_gap=min_gap, max_gap=max_gap, max_depth=max_depth, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mom(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mom(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def obtr(self, signal=None, atr_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = obtr(high=high, low=low, close=close, signal=signal, atr_length=atr_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def osap_intmom(self, near_length=None, far_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = osap_intmom(close=close, near_length=near_length, far_length=far_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def osap_lrrev(self, near_length=None, far_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = osap_lrrev(close=close, near_length=near_length, far_length=far_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def osap_mrrev(self, near_length=None, far_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = osap_mrrev(close=close, near_length=near_length, far_length=far_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ovn_split(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ovn_split(open_=open_, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pfe(self, length=None, smooth=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = pfe(close=close, length=length, smooth=smooth, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pgo(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = pgo(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ppo(self, fast=None, slow=None, scalar=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ppo(close=close, fast=fast, slow=slow, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def psl(self, open_=None, length=None, scalar=None, drift=None, offset=None, **kwargs):
        if open_ is not None:
            open_ = self._get_column(kwargs.pop("open", "open"))

        close = self._get_column(kwargs.pop("close", "close"))
        result = psl(close=close, open_=open_, length=length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pvo(self, fast=None, slow=None, signal=None, scalar=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvo(volume=volume, fast=fast, slow=slow, signal=signal, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def qqe(self, length=None, smooth=None, factor=None, mamode=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = qqe(close=close, length=length, smooth=smooth, factor=factor, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_dip_depth_10_25(self, length=None, avg_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_dip_depth_10_25(high=high, low=low, close=close, length=length, avg_length=avg_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def roc(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = roc(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rsi(self, length=None, scalar=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rsi(close=close, length=length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rsi_divergence(self, rsi_length=None, pivot_left=None, pivot_right=None, min_lookback=None, max_lookback=None, rsi_oversold=None, rsi_overbought=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rsi_divergence(high=high, low=low, close=close, rsi_length=rsi_length, pivot_left=pivot_left, pivot_right=pivot_right, min_lookback=min_lookback, max_lookback=max_lookback, rsi_oversold=rsi_oversold, rsi_overbought=rsi_overbought, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rsx(self, length=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rsx(close=close, length=length, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rvgi(self, length=None, swma_length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rvgi(open_=open_, high=high, low=low, close=close, length=length, swma_length=swma_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def seasons(self, fast=None, slow=None, signal=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = seasons(close=close, fast=fast, slow=slow, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sk_fcb_pos(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sk_fcb_pos(high=high, low=low, close=close, offset=offset,
                            **kwargs)
        return self._post_process(result, **kwargs)

    def sk_rocwb_ratio(self, length=None, band_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sk_rocwb_ratio(close=close, length=length,
                                band_length=band_length, offset=offset,
                                **kwargs)
        return self._post_process(result, **kwargs)

    def slope(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = slope(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def smi(self, fast=None, slow=None, signal=None, scalar=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = smi(close=close, fast=fast, slow=slow, signal=signal, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def squeeze(self, bb_length=None, bb_std=None, kc_length=None, kc_scalar=None, mom_length=None, mom_smooth=None, use_tr=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = squeeze(high=high, low=low, close=close, bb_length=bb_length, bb_std=bb_std, kc_length=kc_length, kc_scalar=kc_scalar, mom_length=mom_length, mom_smooth=mom_smooth, use_tr=use_tr, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def squeeze_pro(self, bb_length=None, bb_std=None, kc_length=None, kc_scalar_wide=None, kc_scalar_normal=None, kc_scalar_narrow=None, mom_length=None, mom_smooth=None, use_tr=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = squeeze_pro(high=high, low=low, close=close, bb_length=bb_length, bb_std=bb_std, kc_length=kc_length, kc_scalar_wide=kc_scalar_wide, kc_scalar_normal=kc_scalar_normal, kc_scalar_narrow=kc_scalar_narrow, mom_length=mom_length, mom_smooth=mom_smooth, use_tr=use_tr, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stc(self, tclength=None, fast=None, slow=None, factor=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stc(close=close, tclength=tclength, fast=fast, slow=slow, factor=factor, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stoch(self, fast_k=None, slow_k=None, slow_d=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = stoch(high=high, low=low, close=close, fast_k=fast_k, slow_k=slow_k, slow_d=slow_d, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stochrsi(self, length=None, rsi_length=None, k=None, d=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = stochrsi(high=high, low=low, close=close, length=length, rsi_length=rsi_length, k=k, d=d, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tao(self, length=None, ma_length=None, midpoint=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = tao(high=high, low=low, close=close, length=length,
                     ma_length=ma_length, midpoint=midpoint, offset=offset,
                     **kwargs)
        return self._post_process(result, **kwargs)

    def td_seq(self, asint=None, offset=None, show_all=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = td_seq(close=close, asint=asint, offset=offset, show_all=show_all, **kwargs)
        return self._post_process(result, **kwargs)

    def trix(self, length=None, signal=None, scalar=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = trix(close=close, length=length, signal=signal, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def trixh(self, length=None, signal=None, scalar=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = trixh(close=close, length=length, signal=signal, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tsi(self, fast=None, slow=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tsi(close=close, fast=fast, slow=slow, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tsmomv(self, length1=None, length2=None, length3=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tsmomv(close=close, length1=length1, length2=length2, length3=length3, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def uo(self, fast=None, medium=None, slow=None, fast_w=None, medium_w=None, slow_w=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = uo(high=high, low=low, close=close, fast=fast, medium=medium, slow=slow, fast_w=fast_w, medium_w=medium_w, slow_w=slow_w, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vwd(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = vwd(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vwmacd(self, fast=None, slow=None, signal=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vwmacd(close=close, volume=volume, fast=fast, slow=slow, signal=signal, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wavetrend(self, n1=None, n2=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = wavetrend(high=high, low=low, close=close, n1=n1, n2=n2, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def willr(self, length=None, percentage=True, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = willr(high=high, low=low, close=close, length=length, percentage=percentage, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Overlap
    def alma(self, length=None, sigma=None, distribution_offset=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = alma(close=close, length=length, sigma=sigma, distribution_offset=distribution_offset, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bpress(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = bpress(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dema(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = dema(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dema2(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = dema2(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def elder_envelope(self, length=None, window=None, coverage=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = elder_envelope(high=high, low=low, close=close, length=length,
                                 window=window, coverage=coverage, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ema(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ema(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ema2(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ema2(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ema_align(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ema_align(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def flag_breakout(self, staff_min_atr=None, staff_min_bars=None,
                      staff_max_bars=None, staff_max_opposite=None,
                      staff_min_r2=None, edge_min_bars=None,
                      edge_max_bars=None, edge_max_width_pct=None,
                      max_edge_slope_ratio=None, min_slope_atr=None,
                      breakout_atr_mult=None, atr_length=None,
                      width_mode=None, emit_pole=False, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = flag_breakout(high=high, low=low, close=close,
                               staff_min_atr=staff_min_atr,
                               staff_min_bars=staff_min_bars,
                               staff_max_bars=staff_max_bars,
                               staff_max_opposite=staff_max_opposite,
                               staff_min_r2=staff_min_r2,
                               edge_min_bars=edge_min_bars,
                               edge_max_bars=edge_max_bars,
                               edge_max_width_pct=edge_max_width_pct,
                               max_edge_slope_ratio=max_edge_slope_ratio,
                               min_slope_atr=min_slope_atr,
                               breakout_atr_mult=breakout_atr_mult,
                               atr_length=atr_length, width_mode=width_mode,
                               emit_pole=emit_pole, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fvg_sweep_magnet(self, fvg_lookback=None, disp_atr_mult=None, atr_len=None, min_gap_atr=None,
                          require_disp=None, max_fvg_age=None, pivot_len=None, liq_keep=None,
                          sweep_wick_mult=None, sweep_confirm=None, magnet_window=None, min_score=None,
                          offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = fvg_sweep_magnet(open_=open_, high=high, low=low, close=close, volume=volume,
                                   fvg_lookback=fvg_lookback, disp_atr_mult=disp_atr_mult, atr_len=atr_len,
                                   min_gap_atr=min_gap_atr, require_disp=require_disp, max_fvg_age=max_fvg_age,
                                   pivot_len=pivot_len, liq_keep=liq_keep, sweep_wick_mult=sweep_wick_mult,
                                   sweep_confirm=sweep_confirm, magnet_window=magnet_window, min_score=min_score,
                                   offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fwma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = fwma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hilo(self, high_length=None, low_length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = hilo(high=high, low=low, close=close, high_length=high_length, low_length=low_length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hl2(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = hl2(high=high, low=low, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hlc3(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = hlc3(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ht_trendline(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht_trendline(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hwma(self, na=None, nb=None, nc=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hwma(close=close, na=na, nb=nb, nc=nc, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def jma(self, length=None, phase=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = jma(close=close, length=length, phase=phase, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kalman_trend(self, q_level=None, q_slope=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kalman_trend(close=close, q_level=q_level, q_slope=q_slope, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kama(self, length=None, fast=None, slow=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kama(close=close, length=length, fast=fast, slow=slow, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ichimoku(self, tenkan=None, kijun=None, senkou=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result, span = ichimoku(high=high, low=low, close=close, tenkan=tenkan, kijun=kijun, senkou=senkou, offset=offset, **kwargs)
        self._add_prefix_suffix(result, **kwargs)
        self._add_prefix_suffix(span, **kwargs)
        self._append(result, **kwargs)
        # return self._post_process(result, **kwargs), span
        return result, span

    def ichimoku_ml(self, tenkan=None, kijun=None, senkou=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        # ichimoku_ml's lengths carry real defaults (9/26/52) that it uses
        # directly in rolling(). Restating them here would duplicate them;
        # passing None would break it. So forward only what the caller set, in
        # a local dict -- do not pollute the kwargs bag `_post_process` sees.
        params = {k: v for k, v in
                  (("tenkan", tenkan), ("kijun", kijun), ("senkou", senkou))
                  if v is not None}
        result = ichimoku_ml(high=high, low=low, close=close, **params, **kwargs)
        # The indicator itself takes no `offset`, so apply it here rather than
        # dropping it: every sibling accessor honors offset, and `strategy()`
        # fans its kwargs into every call, so refusing it would abort a whole
        # bulk run (`df.ta.strategy("overlap", offset=1)`) on this one method.
        offset = get_offset(offset)
        if result is not None:
            if offset != 0:
                result = result.shift(offset)
            # Siblings fill AFTER their shift, inside the indicator. Doing it
            # here keeps `df.ta.strategy(offset=1, fillna=0)` from leaving this
            # one indicator with a different NaN policy from the other forty.
            if "fillna" in kwargs:
                result.fillna(kwargs["fillna"], inplace=True)
            if "fill_method" in kwargs:
                result.fillna(method=kwargs["fill_method"], inplace=True)
        return self._post_process(result, **kwargs)

    def linreg(self, length=None, offset=None, adjust=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = linreg(close=close, length=length, offset=offset, adjust=adjust, **kwargs)
        return self._post_process(result, **kwargs)

    def linreg_channel(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = linreg_channel(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mama(self, fastlimit=None, slowlimit=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mama(close=close, fastlimit=fastlimit, slowlimit=slowlimit,
                      offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ma_disparity(self, length=None, ma_type=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ma_disparity(close=close, length=length, ma_type=ma_type, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mcgd(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mcgd(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def midpoint(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = midpoint(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def midprice(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = midprice(high=high, low=low, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nadaraya_watson_envelope(self, lookback=None, h=None, r=None, atr_length=None, atr_mult=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = nadaraya_watson_envelope(high=high, low=low, close=close, lookback=lookback, h=h, r=r, atr_length=atr_length, atr_mult=atr_mult, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ohlc4(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ohlc4(open_=open_, high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mmar(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mmar(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pwma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = pwma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wilder_rma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = wilder_rma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rma2(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rma2(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rainbow(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rainbow(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sinwma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sinwma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ssf(self, length=None, poles=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ssf(close=close, length=length, poles=poles, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def supertrend(self, length=None, multiplier=None, offset=None, **kwargs):
        # A removed duplicate accessor advertised period/mamode/drift. None are
        # read by overlap/supertrend.py, whose signature is
        # (high, low, close, length, multiplier, offset, **kwargs) and which
        # only pulls fillna/fill_method out of **kwargs -- so all three were
        # silently discarded and the indicator fell back to length=7. Reject
        # all three, not just `period`: a half-guard implies the rest are
        # validated, and they are not.
        unread = {"period", "mamode", "drift"} & kwargs.keys()
        if unread:
            raise TypeError(
                f"supertrend() got {sorted(unread)}; only length, multiplier "
                "and offset are honored"
            )
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = supertrend(high=high, low=low, close=close, length=length, multiplier=multiplier, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def swma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = swma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def supertrend2(self, length=None, multiplier=None, wicks=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = supertrend2(high=high, low=low, close=close, length=length,
                             multiplier=multiplier, wicks=wicks, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def t3_tv(self, length=None, vf=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = t3_tv(close=close, length=length, vf=vf, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def t3(self, length=None, a=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = t3(close=close, length=length, a=a, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tema2(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tema2(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tema(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tema(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def trima(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = trima(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vidya(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = vidya(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vwap(self, anchor=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))

        if not self.datetime_ordered:
            volume.index = self._df.index

        result = vwap(high=high, low=low, close=close, volume=volume, anchor=anchor, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vwma(self, volume=None, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vwma(close=close, volume=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wcp(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = wcp(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wma(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = wma(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def zlma(self, length=None, mamode=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = zlma(close=close, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Performance
    def basedepth(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = basedepth(high=high, low=low, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def max_return(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = max_return(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def log_return(self, length=None, cumulative=False, percent=False, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = log_return(close=close, length=length, cumulative=cumulative, percent=percent, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def maxk(self, length=None, k=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = maxk(close=close, length=length, k=k, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mtd_ret(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = mtd_ret(open_=open_, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def qtd_ret(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = qtd_ret(open_=open_, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ytd_ret(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ytd_ret(open_=open_, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def percent_return(self, length=None, cumulative=False, percent=False, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = percent_return(close=close, length=length, cumulative=cumulative, percent=percent, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def trend_return(self, trend=None, log=True, asbool=None, offset=None, trend_reset=None, **kwargs):
        if trend is None:
            return self._df
        else:
            close = self._get_column(kwargs.pop("close", "close"))
            result = trend_return(close=close, trend=trend, log=log, asbool=asbool, offset=offset, trend_reset=trend_reset, **kwargs)
            return self._post_process(result, **kwargs)

    def seas(self, length=None, years=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = seas(close=close, length=length, years=years, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Statistics
    def adnorm_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = adnorm_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def arch_lm(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = arch_lm(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def atten_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = atten_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bocpd(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = bocpd(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bubbleen_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = bubbleen_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def burst_250(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = burst_250(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_acf_first_min(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_acf_first_min(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def c22_ami2(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_ami2(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_ami_timescale(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_ami_timescale(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def c22_dfa(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_dfa(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_entropy_pairs(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_entropy_pairs(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def c22_forecast_error(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_forecast_error(close=close, length=length, offset=offset,
                                    **kwargs)
        return self._post_process(result, **kwargs)

    def c22_high_fluctuation(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_high_fluctuation(close=close, length=length,
                                      offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_low_freq_power(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_low_freq_power(close=close, length=length, offset=offset,
                                    **kwargs)
        return self._post_process(result, **kwargs)

    def c22_median_freq(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_median_freq(close=close, length=length, offset=offset,
                                 **kwargs)
        return self._post_process(result, **kwargs)

    def c22_mode_10(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_mode_10(close=close, length=length, offset=offset,
                             **kwargs)
        return self._post_process(result, **kwargs)

    def c22_mode_5(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_mode_5(close=close, length=length, offset=offset,
                            **kwargs)
        return self._post_process(result, **kwargs)

    def c22_outlier_timing_neg(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_outlier_timing_neg(close=close, length=length,
                                        offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_outlier_timing_pos(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_outlier_timing_pos(close=close, length=length, offset=offset,
                                        **kwargs)
        return self._post_process(result, **kwargs)

    def c22_periodicity(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_periodicity(close=close, length=length, offset=offset,
                                 **kwargs)
        return self._post_process(result, **kwargs)

    def c22_stretch_decreasing(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_stretch_decreasing(close=close, length=length,
                                        offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def c22_trev(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_trev(close=close, length=length, offset=offset,
                          **kwargs)
        return self._post_process(result, **kwargs)

    def c22_whiten_timescale(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = c22_whiten_timescale(close=close, length=length,
                                      offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def clmx(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = clmx(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def corrdim_100(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = corrdim_100(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cusum(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = cusum(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def diff1_pacf5(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = diff1_pacf5(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def diff2_acf1(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = diff2_acf1(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dispen_100_2_6(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = dispen_100_2_6(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def disten_100_2(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = disten_100_2(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def entlz(self, length=None, base=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = entlz(close=close, length=length, base=base, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def entropy(self, length=None, base=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = entropy(close=close, length=length, base=base, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def eta_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = eta_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ffd(self, d=None, threshold=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ffd(close=close, d=d, threshold=threshold, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def firstzero_ac(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = firstzero_ac(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def flat_spots(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = flat_spots(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fpr_mid20_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = fpr_mid20_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_026(self, mean_length=None, corr_length=None, lag=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_026(high=high, low=low, close=close, mean_length=mean_length,
                           corr_length=corr_length, lag=lag, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_044(self, mean_v_length=None, corr_length=None, decay1_length=None,
                 tsrank1_length=None, delta_length=None, decay2_length=None,
                 tsrank2_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_044(high=high, low=low, close=close, volume=volume,
                           mean_v_length=mean_v_length, corr_length=corr_length,
                           decay1_length=decay1_length, tsrank1_length=tsrank1_length,
                           delta_length=delta_length, decay2_length=decay2_length,
                           tsrank2_length=tsrank2_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_165(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_165(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_189(self, mean_length=None, mad_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_189(close=close, mean_length=mean_length,
                           mad_length=mad_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_190(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_190(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def halflife(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = halflife(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hill_250(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hill_250(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hjorthcx_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hjorthcx_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hjorthmob_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hjorthmob_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hlz_100(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hlz_100(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hurstrs_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hurstrs_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def incren_100_2_2(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = incren_100_2_2(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kpss(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kpss(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ie_asym(self, length=None, mult=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ie_asym(close=close, length=length, mult=mult, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kurtosis(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = kurtosis(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lean_hurst_100(self, length=None, max_lag=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lean_hurst_100(close=close, length=length, max_lag=max_lag,
                                offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lean_tdd_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lean_tdd_20(close=close, length=length, offset=offset,
                             **kwargs)
        return self._post_process(result, **kwargs)

    def levcorr_250(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = levcorr_250(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def level_shift_idx(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = level_shift_idx(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def level_shift_size(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = level_shift_size(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lot_zeroret_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lot_zeroret_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lumpiness(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lumpiness(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def lyapr_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = lyapr_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mad(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mad(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def medbrp_60(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = medbrp_60(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def median(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = median(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def median_ad_hl2(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = median_ad_hl2(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mfhurst_dh_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mfhurst_dh_100(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mpdisc_250(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = mpdisc_250(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nm_mmi_250(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = nm_mmi_250(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def osap_retskew_21(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = osap_retskew_21(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def otsu_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = otsu_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def polvar_100(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = polvar_100(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def quantile(self, length=None, q=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = quantile(close=close, length=length, q=q, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def quantlg_250(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = quantlg_250(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rachev(self, length=None, alpha=None, beta=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rachev(close=close, length=length, alpha=alpha, beta=beta,
                        offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rank(self, lengths=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rank(close=close, lengths=lengths, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_gap_fill_rate_60(self, length=None, min_gap=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_gap_fill_rate_60(open_=open_, high=high, low=low, close=close,
                                     length=length, min_gap=min_gap, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_knot_dslope_40(self, length=None, knot_margin=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_knot_dslope_40(close=close, length=length, knot_margin=knot_margin,
                                   offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_knot_pos_40(self, length=None, knot_margin=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_knot_pos_40(close=close, length=length, knot_margin=knot_margin,
                                offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_quadfit_resid_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_quadfit_resid_20(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rough_vol_120(self, length=None, vv_length=None, max_lag=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rough_vol_120(close=close, length=length, vv_length=vv_length, max_lag=max_lag, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rqa_100_3(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rqa_100_3(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sadf(self, length=None, min_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sadf(close=close, length=length, min_length=min_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sampen_60(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sampen_60(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sdfc_100(self, length=None, trim=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = sdfc_100(close=close, length=length, trim=trim, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def skew(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = skew(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def smt(self, length=None, min_length=None, phi=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = smt(close=close, length=length, min_length=min_length, phi=phi, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stability(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stability(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stdev(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stdev(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stl_seasonal_strength(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stl_seasonal_strength(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stl_spikiness(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stl_spikiness(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stl_trend_strength(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stl_trend_strength(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def svdent_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = svdent_60(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tf_autocorr_1e_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_autocorr_1e_60(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def tf_centroid_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_centroid_20(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tf_dfa_100(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_dfa_100(close=close, length=length, offset=offset,
                            **kwargs)
        return self._post_process(result, **kwargs)

    def tf_higuchi_30(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_higuchi_30(close=close, length=length, offset=offset,
                               **kwargs)
        return self._post_process(result, **kwargs)

    def tf_iqr_ret_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_iqr_ret_60(close=close, length=length, offset=offset,
                               **kwargs)
        return self._post_process(result, **kwargs)

    def tf_spec_entropy_64(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_spec_entropy_64(close=close, length=length, offset=offset,
                                    **kwargs)
        return self._post_process(result, **kwargs)

    def tf_zero_cross_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_zero_cross_20(close=close, length=length, offset=offset,
                                  **kwargs)
        return self._post_process(result, **kwargs)

    def trend_scan(self, horizons=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = trend_scan(close=close, horizons=horizons, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ts_above_mean_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_above_mean_20(close=close, length=length, offset=offset,
                                  **kwargs)
        return self._post_process(result, **kwargs)

    def ts_ac1_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_ac1_60(close=close, length=length, offset=offset,
                           **kwargs)
        return self._post_process(result, **kwargs)

    def ts_aggac_60(self, length=None, maxlag=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_aggac_60(close=close, length=length, maxlag=maxlag,
                             offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ts_binent_20(self, length=None, bins=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_binent_20(close=close, length=length, bins=bins,
                              offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ts_c3_20(self, length=None, lag=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_c3_20(close=close, length=length, lag=lag, offset=offset,
                          **kwargs)
        return self._post_process(result, **kwargs)

    def ts_cid_ce_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_cid_ce_20(close=close, length=length, offset=offset,
                              **kwargs)
        return self._post_process(result, **kwargs)

    def ts_cross_mean_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_cross_mean_20(close=close, length=length, offset=offset,
                                  **kwargs)
        return self._post_process(result, **kwargs)

    def ts_energy_last_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_energy_last_20(close=close, length=length, offset=offset,
                                   **kwargs)
        return self._post_process(result, **kwargs)

    def ts_imq_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_imq_20(close=close, length=length, offset=offset,
                           **kwargs)
        return self._post_process(result, **kwargs)

    def ts_kurt_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_kurt_60(close=close, length=length, offset=offset,
                            **kwargs)
        return self._post_process(result, **kwargs)

    def ts_medskew_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_medskew_20(close=close, length=length, offset=offset,
                               **kwargs)
        return self._post_process(result, **kwargs)

    def ts_peaks_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_peaks_20(close=close, length=length, offset=offset,
                             **kwargs)
        return self._post_process(result, **kwargs)

    def ts_perment_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_perment_20(close=close, length=length, offset=offset,
                               **kwargs)
        return self._post_process(result, **kwargs)

    def ts_q05_60(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_q05_60(close=close, length=length, offset=offset,
                           **kwargs)
        return self._post_process(result, **kwargs)

    def ts_reoccur_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_reoccur_20(close=close, length=length, offset=offset,
                               **kwargs)
        return self._post_process(result, **kwargs)

    def ts_strike_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ts_strike_20(close=close, length=length, offset=offset,
                              **kwargs)
        return self._post_process(result, **kwargs)

    def variance(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = variance(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rolling_sum(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rolling_sum(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def normalize(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = normalize(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def beta(self, other=None, length=None, offset=None, **kwargs):
        """Rolling beta of `close` against `other`.

        `other` defaults to the frame's OWN `high` column, not to a market
        index: a bulk sweep has one frame and cannot fetch a benchmark. That
        default is a placeholder, and `beta` is deliberately absent from
        `Category` and present in `strategy`'s exclusion list because of it --
        the number is only meaningful once a caller names a real benchmark.
        """
        close = self._get_column(kwargs.pop("close", "close"))
        if other is None:
            other = self._get_column(kwargs.pop("other", "high"))
        result = beta(close=close, other=other, length=length, offset=offset,
                      **kwargs)
        return self._post_process(result, **kwargs)

    def covariance(self, other=None, length=None, ddof=None, offset=None,
                   **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        if other is None:
            # NOT raw volume. Defaulting to it made `df.ta.strategy("statistics")`
            # -- the sweep the parent repo actually runs -- silently emit the
            # covariance of price against share count, magnitude ~2.8e5 on a
            # 400-bar fixture: a column no tree can use, at a scale nothing else
            # resembles, from a function whose own docstring says it is not a
            # feature. Both sides are returns here, so the swept column is at
            # least scale-free.
            close = close.pct_change()
            other = self._get_column(
                kwargs.pop("other", "close")).pct_change()
        result = covariance(close=close, other=other, length=length, ddof=ddof,
                            offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pivot(self, anchor=None, kind="Traditional", offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = pivot(high=high, low=low, close=close, anchor=anchor,
                       kind=kind, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def visgr_100(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = visgr_100(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def zscore(self, length=None, std=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = zscore(close=close, length=length, std=std, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Trend
    def adx(self, length=None, scalar=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = adx(high=high, low=low, close=close, length=length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def adxr(self, length=None, scalar=None, mamode=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = adxr(high=high, low=low, close=close, length=length, scalar=scalar, mamode=mamode, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def amat(self, fast=None, slow=None, mamode=None, lookback=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = amat(close=close, fast=fast, slow=slow, mamode=mamode, lookback=lookback, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def aroon(self, length=None, scalar=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = aroon(high=high, low=low, length=length, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def atr_push(self, atr_length=None, breakout_lookback=None, push_window=None,
                 min_push_atr=None, max_push_candles=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = atr_push(open_=open_, high=high, low=low, close=close,
                          atr_length=atr_length, breakout_lookback=breakout_lookback,
                          push_window=push_window, min_push_atr=min_push_atr,
                          max_push_candles=max_push_candles, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def band_cross_retest(self, ma_type=None, len_fast=None, len_slow=None, atr_length=None, min_ext_atr=None, min_vel_atr=None, min_sep_atr=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = band_cross_retest(high=high, low=low, close=close, volume=volume, ma_type=ma_type, len_fast=len_fast, len_slow=len_slow, atr_length=atr_length, min_ext_atr=min_ext_atr, min_vel_atr=min_vel_atr, min_sep_atr=min_sep_atr, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bdi4kewl(self, pivot_left=None, pivot_right=None, impulse_lookback=None,
                 min_impulse_atr=None, min_reversal_atr=None, max_confirmation_bars=None,
                 min_swing_separation_atr=None, context_bars=None, long_rsi_level=None,
                 short_rsi_level=None, long_bb_level=None, short_bb_level=None,
                 activity_volume_ratio=None, activity_range_atr=None,
                 rejection_wick_ratio=None, min_score=None, enable_rescue_branch=None,
                 offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = bdi4kewl(open_=open_, high=high, low=low, close=close, volume=volume,
                           pivot_left=pivot_left, pivot_right=pivot_right,
                           impulse_lookback=impulse_lookback, min_impulse_atr=min_impulse_atr,
                           min_reversal_atr=min_reversal_atr, max_confirmation_bars=max_confirmation_bars,
                           min_swing_separation_atr=min_swing_separation_atr, context_bars=context_bars,
                           long_rsi_level=long_rsi_level, short_rsi_level=short_rsi_level,
                           long_bb_level=long_bb_level, short_bb_level=short_bb_level,
                           activity_volume_ratio=activity_volume_ratio, activity_range_atr=activity_range_atr,
                           rejection_wick_ratio=rejection_wick_ratio, min_score=min_score,
                           enable_rescue_branch=enable_rescue_branch, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bos(self, swing_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = bos(high=high, low=low, close=close, swing_length=swing_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def choch(self, swing_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = choch(high=high, low=low, close=close, swing_length=swing_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def chop(self, length=None, atr_length=None, scalar=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = chop(high=high, low=low, close=close, length=length, atr_length=atr_length, scalar=scalar, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cksp(self, p=None, x=None, q=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = cksp(high=high, low=low, close=close, p=p, x=x, q=q, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def decay(self, length=None, mode=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = decay(close=close, length=length, mode=mode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def decreasing(self, length=None, strict=None, asint=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = decreasing(close=close, length=length, strict=strict, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dpo(self, length=None, centered=False, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = dpo(close=close, length=length, centered=centered, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dtdb(self, pivots=None, tol_atr=None, buf_atr=None, void_atr=None,
             max_wait=None, track_bars=None, max_keep=None, atr_length=None,
             mode=None, dbl_mode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = dtdb(high=high, low=low, close=close, pivots=pivots,
                      tol_atr=tol_atr, buf_atr=buf_atr, void_atr=void_atr,
                      max_wait=max_wait, track_bars=track_bars,
                      max_keep=max_keep, atr_length=atr_length, mode=mode,
                      dbl_mode=dbl_mode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def dx(self, length=None, scalar=None, mamode=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = dx(high=high, low=low, close=close, length=length, scalar=scalar, mamode=mamode, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def expand3_3pct(self, pct=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = expand3_3pct(high=high, low=low, pct=pct, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def equal_highs_lows(self, left=None, right=None, tol_mode=None, atr_length=None, atr_mult=None, pct_tol=None, lookback_pivots=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = equal_highs_lows(high=high, low=low, close=close, left=left, right=right, tol_mode=tol_mode, atr_length=atr_length, atr_mult=atr_mult, pct_tol=pct_tol, lookback_pivots=lookback_pivots, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fvg(self, max_zones=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = fvg(high=high, low=low, close=close, max_zones=max_zones, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_069(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_069(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_098(self, length=None, reversal_length=None, threshold=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_098(close=close, length=length, reversal_length=reversal_length,
                           threshold=threshold, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def head_shoulders(self, left=None, right=None, tol=None, max_wait=None,
                       offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = head_shoulders(high=high, low=low, close=close, left=left,
                                right=right, tol=tol, max_wait=max_wait,
                                offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rounding_cup(self, length=None, handle=None, curv_min=None,
                     sym_tol=None, min_depth=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rounding_cup(close=close, length=length, handle=handle,
                              curv_min=curv_min, sym_tol=sym_tol,
                              min_depth=min_depth, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def triangle_wedge(self, left=None, right=None, max_wait=None,
                       offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = triangle_wedge(high=high, low=low, close=close, left=left,
                                right=right, max_wait=max_wait,
                                offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def triple_top_bottom(self, left=None, right=None, tol=None,
                          max_wait=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = triple_top_bottom(high=high, low=low, close=close, left=left,
                                   right=right, tol=tol, max_wait=max_wait,
                                   offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def increasing(self, length=None, strict=None, asint=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = increasing(close=close, length=length, strict=strict, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def inverse_fvg(self, atr_len=None, vol_mult=None, max_fvg_age=None,
                    max_ifvg=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = inverse_fvg(high=high, low=low, close=close, atr_len=atr_len,
                             vol_mult=vol_mult, max_fvg_age=max_fvg_age,
                             max_ifvg=max_ifvg, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def j_chandelier_dist(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_chandelier_dist(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def j_kaufmanstop_dist(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_kaufmanstop_dist(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def j_safezone_dist(self, offset=None, **kwargs):
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_safezone_dist(low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def liquidity_compression_box(self, window=None, atr_length=None, max_atr_mult=None, min_wick_touches=None, max_body_pct=None, touch_tol_pct=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        open_ = self._get_column(kwargs.pop("open", "open"))
        result = liquidity_compression_box(high=high, low=low, close=close, open_=open_, window=window, atr_length=atr_length, max_atr_mult=max_atr_mult, min_wick_touches=min_wick_touches, max_body_pct=max_body_pct, touch_tol_pct=touch_tol_pct, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def liquidity_sweep(self, swing_len=None, atr_len=None, atr_mult=None, max_levels=None,
                         max_age=None, mode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = liquidity_sweep(high=high, low=low, close=close, swing_len=swing_len, atr_len=atr_len,
                                  atr_mult=atr_mult, max_levels=max_levels, max_age=max_age, mode=mode,
                                  offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def smc_sweep(self, length=None, wick_mult=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = smc_sweep(open_=open_, high=high, low=low, close=close, length=length, wick_mult=wick_mult, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def long_run(self, fast=None, slow=None, length=None, offset=None, **kwargs):
        if fast is None and slow is None:
            return self._df
        else:
            result = long_run(fast=fast, slow=slow, length=length, offset=offset, **kwargs)
            return self._post_process(result, **kwargs)

    def psar(self, af=None, max_af=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", None))
        result = psar(high=high, low=low, close=close, af=af, max_af=max_af, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sarext(self, startvalue=None, offsetonreverse=None,
               accelerationinitlong=None, accelerationlong=None,
               accelerationmaxlong=None, accelerationinitshort=None,
               accelerationshort=None, accelerationmaxshort=None, offset=None,
               **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sarext(high=high, low=low, close=close, startvalue=startvalue,
                        offsetonreverse=offsetonreverse,
                        accelerationinitlong=accelerationinitlong,
                        accelerationlong=accelerationlong,
                        accelerationmaxlong=accelerationmaxlong,
                        accelerationinitshort=accelerationinitshort,
                        accelerationshort=accelerationshort,
                        accelerationmaxshort=accelerationmaxshort,
                        offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pmax(self, length=None, multiplier=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = pmax(high=high, low=low, close=close, length=length, multiplier=multiplier, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def priorday_fib(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = priorday_fib(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def priormonth_range(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = priormonth_range(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nwog(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = nwog(open_=open_, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ob(self, max_zones=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ob(open_=open_, high=high, low=low, close=close, max_zones=max_zones, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def qstick(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = qstick(open_=open_, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_adx3_med10(self, adx_length=None, length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_adx3_med10(high=high, low=low, close=close, adx_length=adx_length, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_adx8_med20(self, adx_length=None, length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_adx8_med20(high=high, low=low, close=close, adx_length=adx_length, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_lh_run(self, cap=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        result = rd_lh_run(high=high, cap=cap, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rejection_blocks(self, swing_len=None, min_wick_ratio=None, min_wick_atr=None,
                          atr_len=None, max_zones=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rejection_blocks(open_=open_, high=high, low=low, close=close, swing_len=swing_len,
                                   min_wick_ratio=min_wick_ratio, min_wick_atr=min_wick_atr,
                                   atr_len=atr_len, max_zones=max_zones, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sd_zone_pro(self, pivot_length=None, group=None, max_bar_dist=None,
                    merge_tol_mult=None, atr_length=None, box_atr_mult=None,
                    max_boxes=None, vol_length=None, merge_cross_side=None,
                    offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = sd_zone_pro(high=high, low=low, close=close, volume=volume,
                             pivot_length=pivot_length, group=group,
                             max_bar_dist=max_bar_dist, merge_tol_mult=merge_tol_mult,
                             atr_length=atr_length, box_atr_mult=box_atr_mult,
                             max_boxes=max_boxes, vol_length=vol_length,
                             merge_cross_side=merge_cross_side, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sr_corridor(self, pivot_left=None, pivot_right=None, atr_length=None,
                    zone_atr=None, invalidation_atr=None, max_zones=None,
                    offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sr_corridor(high=high, low=low, close=close,
                             pivot_left=pivot_left, pivot_right=pivot_right,
                             atr_length=atr_length, zone_atr=zone_atr,
                             invalidation_atr=invalidation_atr,
                             max_zones=max_zones, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sr_decay(self, swing_len=None, max_levels=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sr_decay(high=high, low=low, close=close, swing_len=swing_len,
                           max_levels=max_levels, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sr_force(self, swing_len=None, retest_lookback=None, touch_tol_pct=None,
                 debounce_bars=None, max_levels=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sr_force(high=high, low=low, close=close, swing_len=swing_len,
                           retest_lookback=retest_lookback, touch_tol_pct=touch_tol_pct,
                           debounce_bars=debounce_bars, max_levels=max_levels,
                           offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def renko_trend(self, brick_pct=None, brick_fixed=None, max_iterations=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = renko_trend(close=close, brick_pct=brick_pct, brick_fixed=brick_fixed, max_iterations=max_iterations, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ribbon_concordance(self, ma_type=None, base_length=None, spacing=None, ribbon_size=None, smooth_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ribbon_concordance(close=close, ma_type=ma_type, base_length=base_length, spacing=spacing, ribbon_size=ribbon_size, smooth_length=smooth_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def short_run(self, fast=None, slow=None, length=None, offset=None, **kwargs):
        if fast is None and slow is None:
            return self._df
        else:
            result = short_run(fast=fast, slow=slow, length=length, offset=offset, **kwargs)
            return self._post_process(result, **kwargs)

    def siderun_50(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = siderun_50(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # NOTE: a second `supertrend` accessor used to live here, taking `period=`
    # and forwarding it to overlap/supertrend.py, whose signature is `length=`.
    # `period` landed in **kwargs and was silently discarded, so
    # `df.ta.supertrend(period=10)` returned SUPERT_7_3.0 (the default length),
    # not SUPERT_10_3.0. Being defined second, it also shadowed the correct
    # accessor above. Removed 2026-07-29; use `length=`.

    def sphinx_unicorn(self, swing=None, fvg_look=None, strict=None, need_disp=None, need_bpr=None,
                       bpr_look=None, disp_min_pct=None, disp_ratio=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sphinx_unicorn(high=high, low=low, close=close, swing=swing, fvg_look=fvg_look,
                                 strict=strict, need_disp=need_disp, need_bpr=need_bpr, bpr_look=bpr_look,
                                 disp_min_pct=disp_min_pct, disp_ratio=disp_ratio, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ttm_trend(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ttm_trend(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tvstop(self, atr_length=None, mult=None, multm=None, vmax=None,
               mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = tvstop(high=high, low=low, close=close,
                        atr_length=atr_length, mult=mult, multm=multm,
                        vmax=vmax, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vortex(self, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = vortex(high=high, low=low, close=close, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stiffness(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stiffness(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def swing_equilibrium(self, left=None, right=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = swing_equilibrium(high=high, low=low, close=close, left=left, right=right, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tdi(self, length=None, multiple=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tdi(close=close, length=length, multiple=multiple, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tsignals(self, asbool=None, trend_reset=0, trade_offset=None, drift=None, offset=None, **kwargs):
        trend = self._get_column(kwargs.pop("close", "close"))
        result = tsignals(trend=trend, asbool=asbool, trend_reset=trend_reset, trade_offset=trade_offset, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vhf(self, length=None, drift=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = vhf(close=close, length=length, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def volume_sr_zones(self, pivot_length=None, vol_length=None, vol_mult=None, atr_length=None, zone_atr_mult=None, max_levels=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = volume_sr_zones(high=high, low=low, close=close, volume=volume, pivot_length=pivot_length, vol_length=vol_length, vol_mult=vol_mult, atr_length=atr_length, zone_atr_mult=zone_atr_mult, max_levels=max_levels, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def xsignals(self, xa=None, xb=None, above=True, long=True, asbool=None, trend_reset=0, trade_offset=None, offset=None, **kwargs):
        signal = self._get_column(kwargs.pop("close", "close"))
        result = xsignals(signal=signal, xa=xa, xb=xb, above=above, long=long, asbool=asbool, trend_reset=trend_reset, trade_offset=trade_offset, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def zigzag(self, pct_threshold=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = zigzag(close=close, pct_threshold=pct_threshold, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def zigzag_fib(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = zigzag_fib(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Utility
    def above(self, asint=True, offset=None, **kwargs):
        a = self._get_column(kwargs.pop("close", "a"))
        b = self._get_column(kwargs.pop("close", "b"))
        result = above(series_a=a, series_b=b, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def above_value(self, value=None, asint=True, offset=None, **kwargs):
        a = self._get_column(kwargs.pop("close", "a"))
        result = above_value(series_a=a, value=value, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def below(self, asint=True, offset=None, **kwargs):
        a = self._get_column(kwargs.pop("close", "a"))
        b = self._get_column(kwargs.pop("close", "b"))
        result = below(series_a=a, series_b=b, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def below_value(self, value=None, asint=True, offset=None, **kwargs):
        a = self._get_column(kwargs.pop("close", "a"))
        result = below_value(series_a=a, value=value, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cross(self, above=True, asint=True, offset=None, **kwargs):
        a = self._get_column(kwargs.pop("close", "a"))
        b = self._get_column(kwargs.pop("close", "b"))
        result = cross(series_a=a, series_b=b, above=above, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cross_value(self, value=None, above=True, asint=True, offset=None, **kwargs):
        a = self._get_column(a, f"{a}")
        result = cross_value(series_a=a, value=value, above=above, asint=asint, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Volatility
    def aberration(self, length=None, atr_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = aberration(high=high, low=low, close=close, length=length, atr_length=atr_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def accbands(self, length=None, c=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = accbands(high=high, low=low, close=close, length=length, c=c, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def atr(self, length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = atr(high=high, low=low, close=close, length=length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def atr2(self, length=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = atr2(high=high, low=low, close=close, length=length, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def atr_ma_multiple(self, atr_length=None, ma_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = atr_ma_multiple(high=high, low=low, close=close, atr_length=atr_length, ma_length=ma_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bbands(self, length=None, std=None, mamode=None, offset=None, **kwargs):
        close  = self._get_column(kwargs.pop("close", "close"))
        result = bbands(close=close, length=length, std=std, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def corwin_schultz(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = corwin_schultz(high=high, low=low, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cvi(self, length=None, roc_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = cvi(high=high, low=low, length=length, roc_length=roc_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def donchian(self, lower_length=None, upper_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = donchian(high=high, low=low, lower_length=lower_length, upper_length=upper_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def edge(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = edge(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_023(self, std_length=None, smooth_length=None, smooth_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_023(close=close, std_length=std_length, smooth_length=smooth_length,
                           smooth_weight=smooth_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_109(self, smooth1_length=None, smooth1_weight=None, smooth2_length=None,
                 smooth2_weight=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = g191_109(high=high, low=low, smooth1_length=smooth1_length,
                           smooth1_weight=smooth1_weight, smooth2_length=smooth2_length,
                           smooth2_weight=smooth2_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_158(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_158(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_160(self, std_length=None, smooth_length=None, smooth_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_160(close=close, std_length=std_length, smooth_length=smooth_length,
                           smooth_weight=smooth_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_174(self, std_length=None, smooth_length=None, smooth_weight=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = g191_174(close=close, std_length=std_length, smooth_length=smooth_length,
                           smooth_weight=smooth_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_188(self, smooth_length=None, smooth_weight=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = g191_188(high=high, low=low, smooth_length=smooth_length,
                           smooth_weight=smooth_weight, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def garman_klass(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = garman_klass(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def grimesfree(self, length=None, scalar=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = grimesfree(high=high, low=low, close=close, length=length, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def har_park(self, short_length=None, medium_length=None, long_length=None, fit_window=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = har_park(high=high, low=low, close=close, short_length=short_length, medium_length=medium_length, long_length=long_length, fit_window=fit_window, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hwc(self, na=None, nb=None, nc=None, nd=None, scalar=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = hwc(close=close, na=na, nb=nb, nc=nc, nd=nd, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kc(self, length=None, scalar=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = kc(high=high, low=low, close=close, length=length, scalar=scalar, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)



    def pzo(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = pzo(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def shockvr(self, length=None, lag=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = shockvr(high=high, low=low, close=close, length=length, lag=lag, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vzo(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vzo(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def szo(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = szo(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)


    def wpo(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = wpo(high=high, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)


    def ht(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ht(close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)


    def frama(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = frama(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)



    def vstop(self, length=None, factor=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = vstop(high=high, low=low, close=close, length=length, factor=factor, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vstop2(self, length=None, factor=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = vstop2(high=high, low=low, close=close, length=length, factor=factor, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stc_tv(self, fast=None, slow=None, cycle=None, d1=None, d2=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = stc_tv(close=close, fast=fast, slow=slow, cycle=cycle, d1=d1, d2=d2, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def massi(self, fast=None, slow=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = massi(high=high, low=low, fast=fast, slow=slow, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def j_damiani(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = j_damiani(high=high, low=low, close=close, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def natr(self, length=None, mamode=None, scalar=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = natr(high=high, low=low, close=close, length=length, mamode=mamode, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nm_price_density_10(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = nm_price_density_10(high=high, low=low, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tf_median_absdiff_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = tf_median_absdiff_20(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def voa_10(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = voa_10(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def volvol(self, length=None, natr_length=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = volvol(high=high, low=low, close=close, length=length, natr_length=natr_length, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wavepm(self, length=None, lookback=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = wavepm(close=close, length=length, lookback=lookback,
                        offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def wvma(self, lengths=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = wvma(close=close, volume=volume, lengths=lengths, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pdist(self, drift=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = pdist(open_=open_, high=high, low=low, close=close, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def range_compress_run(self, cap=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = range_compress_run(high=high, low=low, cap=cap, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_range_contraction(self, n=None, short=None, long=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = rd_range_contraction(high=high, low=low, n=n, short=short, long=long, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_std_ratio_20_60(self, length=None, avg_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = rd_std_ratio_20_60(close=close, length=length, avg_length=avg_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def range_profile(self, lookback=None, ob_os_level=None, bins=None, min_range_pct=None, require_coherent_bars=True, emit_osc=False, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = range_profile(high=high, low=low, close=close, lookback=lookback, ob_os_level=ob_os_level, bins=bins, min_range_pct=min_range_pct, require_coherent_bars=require_coherent_bars, emit_osc=emit_osc, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_range100_pct500(self, length=None, pctlen=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = rd_range100_pct500(high=high, low=low, length=length, pctlen=pctlen, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rogers_satchell(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rogers_satchell(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def roll_spread(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = roll_spread(close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rrove(self, length=None, power=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rrove(high=high, low=low, close=close, length=length, power=power, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rvi(self, length=None, scalar=None, refined=None, thirds=None, mamode=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = rvi(high=high, low=low, close=close, length=length, scalar=scalar, refined=refined, thirds=thirds, mamode=mamode, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def inrange_count(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        result = inrange_count(high=high, low=low, length=length,
                               offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def sk_fcb_width(self, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = sk_fcb_width(high=high, low=low, close=close, offset=offset,
                              **kwargs)
        return self._post_process(result, **kwargs)

    def thermo(self, long=None, short= None, length=None, mamode=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = thermo(high=high, low=low, close=close, long=long, short=short, length=length, mamode=mamode, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def true_range(self, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = true_range(high=high, low=low, close=close, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ttr_snr_20(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = ttr_snr_20(high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ui(self, length=None, scalar=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = ui(close=close, length=length, scalar=scalar, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vshk(self, half_life=None, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        result = vshk(close=close, half_life=half_life, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def yang_zhang(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        result = yang_zhang(open_=open_, high=high, low=low, close=close, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    # Volume
    def a101_026(self, vol_rank_length=None, high_rank_length=None, corr_length=None,
                 max_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_026(high=high, volume=volume, vol_rank_length=vol_rank_length,
                           high_rank_length=high_rank_length, corr_length=corr_length,
                           max_length=max_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_035(self, vol_length=None, price_length=None, return_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_035(high=high, low=low, close=close, volume=volume,
                           vol_length=vol_length, price_length=price_length,
                           return_length=return_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def a101_058(self, corr_length=None, decay_length=None, rank_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = a101_058(high=high, low=low, close=close, volume=volume,
                           corr_length=corr_length, decay_length=decay_length,
                           rank_length=rank_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ad(self, open_=None, signed=True, offset=None, **kwargs):
        if open_ is not None:
            open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = ad(high=high, low=low, close=close, volume=volume, open_=open_, signed=signed, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def adosc(self, open_=None, fast=None, slow=None, signed=True, offset=None, **kwargs):
        if open_ is not None:
            open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = adosc(high=high, low=low, close=close, volume=volume, open_=open_, fast=fast, slow=slow, signed=signed, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def amihud(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = amihud(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def aobv(self, fast=None, slow=None, mamode=None, max_lookback=None, min_lookback=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = aobv(close=close, volume=volume, fast=fast, slow=slow, mamode=mamode, max_lookback=max_lookback, min_lookback=min_lookback, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def avwap_z(self, anchor=None, min_samples=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = avwap_z(high=high, low=low, close=close, volume=volume, anchor=anchor,
                          min_samples=min_samples, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def b2_vol_above_mid_20(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = b2_vol_above_mid_20(high=high, low=low, close=close, volume=volume,
                                      length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def bw_mfi(self, length=None, raw=False, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = bw_mfi(high=high, low=low, close=close, volume=volume, length=length, raw=raw, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def cmf(self, open_=None, length=None, offset=None, **kwargs):
        if open_ is not None:
            open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = cmf(high=high, low=low, close=close, volume=volume, open_=open_, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ddays(self, length=None, loss=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = ddays(close=close, volume=volume, length=length, loss=loss, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def demand(self, length=None, vol_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = demand(high=high, low=low, close=close, volume=volume, length=length, vol_length=vol_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def efi(self, length=None, mamode=None, offset=None, drift=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = efi(close=close, volume=volume, length=length, offset=offset, mamode=mamode, drift=drift, **kwargs)
        return self._post_process(result, **kwargs)

    def eom(self, length=None, divisor=None, offset=None, drift=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = eom(high=high, low=low, close=close, volume=volume, length=length, divisor=divisor, offset=offset, drift=drift, **kwargs)
        return self._post_process(result, **kwargs)

    def fispike(self, ema_length=None, window=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = fispike(close=close, volume=volume, ema_length=ema_length, window=window, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fn_baspn_net(self, slow=None, fast=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = fn_baspn_net(high=high, low=low, close=close, volume=volume, slow=slow, fast=fast, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def fve(self, length=None, cutoff=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = fve(high=high, low=low, close=close, volume=volume, length=length, cutoff=cutoff, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_040(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_040(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_043(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_043(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_076(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_076(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_080(self, length=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_080(volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_111(self, smooth1_length=None, smooth1_weight=None, smooth2_length=None,
                 smooth2_weight=None, mean_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_111(high=high, low=low, close=close, volume=volume,
                           smooth1_length=smooth1_length, smooth1_weight=smooth1_weight,
                           smooth2_length=smooth2_length, smooth2_weight=smooth2_weight,
                           mean_length=mean_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_144(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_144(high=high, low=low, close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_145(self, fast=None, slow=None, norm=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_145(volume=volume, fast=fast, slow=slow, norm=norm, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def g191_191(self, mean_length=None, corr_length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = g191_191(high=high, low=low, close=close, volume=volume, mean_length=mean_length,
                           corr_length=corr_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def hvbal(self, length=None, adv=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = hvbal(close=close, volume=volume, length=length, adv=adv, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def kvo(self, fast=None, slow=None, signal=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = kvo(high=high, low=low, close=close, volume=volume, fast=fast, slow=slow, signal=signal, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def maxvol_adv(self, short=None, long=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = maxvol_adv(volume=volume, short=short, long=long, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def mfi(self, length=None, drift=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = mfi(high=high, low=low, close=close, volume=volume, length=length, drift=drift, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nm_effort_result_20(self, length=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = nm_effort_result_20(high=high, low=low, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def nvi(self, length=None, initial=None, signed=True, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = nvi(close=close, volume=volume, length=length, initial=initial, signed=signed, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def obv(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = obv(close=close, volume=volume, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def osap_voltrend_60(self, length=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = osap_voltrend_60(volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def ovsup(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = ovsup(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pimpact_21(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        open_ = self._get_column(kwargs.pop("open", "open"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pimpact_21(close=close, open_=open_, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pocket_pivot(self, length=None, max_offset_pct=None, lookback=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pocket_pivot(close=close, open_=open_, high=high, low=low, volume=volume, length=length, max_offset_pct=max_offset_pct, lookback=lookback, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pvcorr(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvcorr(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pvi(self, length=None, initial=None, signed=True, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvi(close=close, volume=volume, length=length, initial=initial, signed=signed, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pvol(self, volume=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvol(close=close, volume=volume, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def pvr(self, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvr(close=close, volume=volume)
        return self._post_process(result, **kwargs)

    def pvt(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = pvt(close=close, volume=volume, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_corr_c_obv_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = rd_corr_c_obv_20(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_obv_dev5(self, length=None, vol_length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = rd_obv_dev5(close=close, volume=volume, length=length, vol_length=vol_length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def rd_vwio_10(self, length=None, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = rd_vwio_10(open_=open_, close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def stetsonj_pv_20(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = stetsonj_pv_20(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tod_profile(self, length=None, bb_length=None, bb_std=None,
                    min_samples=None, scope=None, tz=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = tod_profile(close=close, volume=volume, length=length,
                             bb_length=bb_length, bb_std=bb_std,
                             min_samples=min_samples, scope=scope, tz=tz,
                             offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def tsv(self, length=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = tsv(close=close, volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vcnt_20(self, length=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vcnt_20(volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vdu(self, short=None, long=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vdu(volume=volume, short=short, long=long, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vfi(self, length=None, coef=None, vcoef=None, mamode=None, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vfi(high=high, low=low, close=close, volume=volume, length=length, coef=coef, vcoef=vcoef, mamode=mamode, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vol_delta(self, offset=None, **kwargs):
        open_ = self._get_column(kwargs.pop("open", "open"))
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vol_delta(open_=open_, high=high, low=low, close=close, volume=volume, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vol_sign_rev(self, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vol_sign_rev(close=close, volume=volume, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def volcv(self, length=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = volcv(volume=volume, length=length, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vpci(self, short=None, long=None, offset=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vpci(close=close, volume=volume, short=short, long=long, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def vsumd(self, lengths=None, offset=None, **kwargs):
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vsumd(volume=volume, lengths=lengths, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)

    def up_and_down_volume(self, lower=None, anchor=None, **kwargs):
        result = up_and_down_volume(lower=lower, anchor=anchor, **kwargs)
        return self._post_process(result, **kwargs)

    def volume_delta(self, lower=None, anchor=None, cumulative_period=None,
                     **kwargs):
        result = volume_delta(lower=lower, anchor=anchor,
                              cumulative_period=cumulative_period, **kwargs)
        return self._post_process(result, **kwargs)

    def vp(self, width=None, percent=None, **kwargs):
        close = self._get_column(kwargs.pop("close", "close"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = vp(close=close, volume=volume, width=width, percent=percent, **kwargs)
        return self._post_process(result, **kwargs)

    def weis_wave(self, method=None, value=None, price_source=None, use_true_range=None,
                  oscillating=False, normalize=False, offset=None, **kwargs):
        high = self._get_column(kwargs.pop("high", "high"))
        low = self._get_column(kwargs.pop("low", "low"))
        close = self._get_column(kwargs.pop("close", "close"))
        open_ = self._get_column(kwargs.pop("open", "open"))
        volume = self._get_column(kwargs.pop("volume", "volume"))
        result = weis_wave(high=high, low=low, close=close, open_=open_, volume=volume, method=method, value=value, price_source=price_source, use_true_range=use_true_range, oscillating=oscillating, normalize=normalize, offset=offset, **kwargs)
        return self._post_process(result, **kwargs)
